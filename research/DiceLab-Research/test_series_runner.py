"""Integration tests using temporary ledgers, real entries and the local Node judge.

Run in the MCP environment: python -B -m unittest -v test_series_runner
Only the deliberate interrupt is injected. Requests go through the MCP dispatch
and locking layer. The SDK transport checks are in the separate check scripts.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from mcp_service import SAMPLE, invoke
import studio

MATCH = dict(version=1, scenario='d-steady', batch=7, games=64)
RANGE = dict(MATCH, games=1024)
COUNTER = '''
def initialize():
    return {"n": 0}

def begin_game(memory, context):
    return {"tag": memory["n"]}

def decide(o):
    return o["legal_actions"][0]

def update(memory, game_state, result):
    return {"n": memory["n"] + 1}
'''


class RunnerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=studio.HERE, prefix='temporary-series-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.s = studio.Study('runner', self.root, limit=1024)

    def call(self, name, **args):
        return invoke(self.s, name, args)

    def submit(self, code=SAMPLE):
        return self.call('submit_strategy', code=code, note='临时集成测试')['version']

    def budget(self, used, reserved=0, **args):
        record = self.call('get_budget', **args)
        self.assertEqual((record['used'], record['reserved'], record['available']),
                         (used, reserved, 1024-used-reserved))
        return record

    def test_preview_bounds_and_budget(self):
        self.submit()
        self.call('run_experiment', **dict(MATCH, batch=1))
        report = self.s.path/'report.json'
        before = report.read_bytes()
        quote = self.call('run_series', dry_run=True, **RANGE)
        self.assertFalse(quote['can_run'])
        self.assertEqual((quote['additional_games'], quote['available']), (1024, 960))
        with self.assertRaises(ValueError):
            self.call('run_series', **RANGE)
        self.assertEqual(len(self.budget(64)['experiments']), 1)
        for change in (dict(games=128), dict(batch=99985), dict(batch=0),
                       dict(version=2), dict(scenario='switch'), dict(dry_run=1)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.call('run_series', **dict(dict(RANGE, dry_run=True), **change))
        edge = self.call('run_series', dry_run=True, **dict(RANGE, batch=99984))
        self.assertEqual(edge['last_batch'], 99999)
        default = self.call('run_series', dry_run=True, version=1, scenario='e-veil', batch=1)
        self.assertEqual(default['additional_games'], 4096)
        self.assertEqual(before, report.read_bytes())
        self.assertEqual(len(list(self.s.path.glob('E*.sqlite'))), 1)

    def test_concurrent_same_range_and_single_call(self):
        self.submit()
        gate = threading.Barrier(3)
        def start(name, payload):
            other = studio.Study('runner', self.root)
            gate.wait(timeout=15)
            return invoke(other, name, payload)
        with ThreadPoolExecutor(3) as pool:
            futures = [pool.submit(start, 'run_series', RANGE) for _ in range(2)]
            single = pool.submit(start, 'run_experiment', dict(MATCH, batch=11))
            a, b = [x.result() for x in futures]
            self.assertEqual(a, b)
            self.assertEqual(a['experiments'][4], single.result()['experiment'])
        self.assertEqual(len(set(a['experiments'])), 16)
        self.assertEqual(len(self.budget(1024)['experiments']), 16)
        self.assertEqual(self.s.export(), json.loads((self.s.path/'report.json').read_bytes()))
        quote = self.call('run_series', dry_run=True, **RANGE)
        self.assertTrue(quote['can_run'])
        self.assertEqual((quote['completed'], quote['additional_games']), (16, 0))
        page = self.budget(1024, offset=8, limit=5)
        self.assertEqual(page['page']['next_offset'], 13)
        self.assertEqual(len(page['experiments']), 5)
        self.assertIsNone(self.budget(1024, offset=13, limit=5)['page']['next_offset'])

    def test_interrupted_in_third_series(self):
        self.submit(COUNTER)
        original = self.s.simulate
        def interrupt(db, job):
            if job['batch'] == 9:
                original(db, job, until=32)
                raise InterruptedError('injected midway through series 3')
            return original(db, job)

        with patch.object(self.s, 'simulate', interrupt), self.assertRaises(InterruptedError):
            self.call('run_series', **RANGE)
        jobs = self.budget(128, 64)['experiments']
        self.assertEqual([j['status'] for j in jobs], ['done', 'done', 'pending'])
        self.assertEqual(jobs[-1]['completed'], 32)
        self.s = studio.Study('runner', self.root)
        pre = self.call('run_series', dry_run=True, **RANGE)
        self.assertEqual((pre['completed'], pre['pending'], pre['additional_games']), (2, 1, 832))
        done = self.call('run_series', **RANGE)
        self.budget(1024)
        self.assertEqual(done['experiments'][:3], [j['experiment'] for j in jobs])
        self.assertEqual(done['stats']['focus']['games'], 16*8)
        for i, eid in enumerate(done['experiments']):
            with closing(studio.connect(self.s.runfile(eid))) as db:
                values = [json.loads(r[0])['tags'] for r in db.execute('SELECT body FROM games ORDER BY i')]
                self.assertEqual(values, [[j, j] for j in range(64)])
                if i == 2:
                    # Judge replays every action and checks both final memories.
                    self.assertTrue(studio.lab.verify(db, True)['replayed'])

    def test_runtime_failure_stops_and_charges_only_failed_match(self):
        # The opening probe passes. The second game's tag is invalid.
        self.submit(COUNTER.replace('memory["n"] + 1', '256'))
        failed = self.call('run_series', **RANGE)
        self.assertEqual((failed['status'], failed['failed_batch']), ('failed', 7))
        self.assertEqual(len(self.budget(64)['experiments']), 1)
        pre = self.call('run_series', dry_run=True, **RANGE)
        self.assertEqual(pre['failed'], [failed['experiment']])
        self.assertFalse(pre['can_run'])
        with self.assertRaises(ValueError):
            self.call('run_series', **RANGE)
        self.budget(64)

    def test_read_only_pairing_and_missing_file(self):
        self.submit()
        self.submit(COUNTER)
        a = self.call('run_series', **MATCH)
        args = dict(scenario=MATCH['scenario'], batch=7, baseline=1, candidate=2, games=64)
        with self.assertRaises(ValueError):
            self.call('compare_versions', **args)
        self.budget(64)
        self.call('run_series', **dict(MATCH, version=2))
        before = (self.s.path/'report.json').read_bytes()
        pair = self.call('compare_versions', **args)
        self.assertEqual(pair['stats']['focus']['verdict'], 'inconclusive')
        self.assertEqual(before, (self.s.path/'report.json').read_bytes())
        path = self.s.runfile(a['experiments'][0])
        path.unlink()
        with self.assertRaises(ValueError):
            self.call('compare_versions', **args)
        self.assertFalse(path.exists())
        self.budget(128)

    def test_missing_completed_file_blocks_entire_extension(self):
        # Even if the missing batch is the last one, no earlier gaps may be run.
        self.submit()
        eid = self.call('run_series', **dict(MATCH, batch=22))['experiments'][0]
        path = self.s.runfile(eid)
        path.unlink()
        for preview in (True, False):
            with self.subTest(preview=preview), self.assertRaisesRegex(ValueError, '缺失实验文件 '+eid):
                self.call('run_series', dry_run=preview, **RANGE)
            self.assertFalse(path.exists())
            self.assertEqual(len(self.budget(64)['experiments']), 1)

    def test_reused_receipt_is_checked(self):
        self.submit()
        eid = self.call('run_series', **MATCH)['experiments'][0]
        with closing(studio.connect(self.s.ledger)) as db, db:
            raw = db.execute('SELECT details FROM jobs WHERE experiment=?', (eid,)).fetchone()[0]
            changed = json.loads(raw)
            changed['wins'] += 1
            db.execute('UPDATE jobs SET details=? WHERE experiment=?', (json.dumps(changed), eid))
        with self.assertRaises(ValueError):
            self.call('run_series', **MATCH)
        with closing(studio.connect(self.s.ledger)) as db, db:
            db.execute('UPDATE jobs SET details=? WHERE experiment=?', (raw, eid))
        with closing(studio.connect(self.s.runfile(eid))) as db, db:
            db.execute('DELETE FROM games WHERE i=5')
        with self.assertRaises(ValueError):
            self.call('run_series', **MATCH)
        self.budget(64)

    def test_finalization_blocks_extension(self):
        self.submit()
        done = self.call('run_series', **MATCH)
        self.call('finalize_strategy', version=1, experiment=done['experiments'][0])
        self.assertEqual(self.call('run_series', **MATCH), done)
        self.assertFalse(self.call('run_series', **RANGE, dry_run=True)['can_run'])
        with self.assertRaises(ValueError):
            self.call('run_series', **RANGE)
        self.budget(64)


if __name__ == '__main__':
    unittest.main()
