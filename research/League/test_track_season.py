"""Exercise the local host commands using only temporary frozen projects."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import entries
import league
import season
import track_season as host

FIXED = 'research-fixed'
ADAPTIVE = 'research-adaptive'
STATIC = 'def decide(o): return 0 if o["history"] else 19'
LEARNER = """def initialize():
    return {"losses": 0}
def begin_game(memory, context):
    return {"tag": memory["losses"] % 2}
def decide(o):
    return 0 if o["history"] else 19 + o["game_state"]["tag"]
def update(memory, game_state, result):
    return {"losses": memory["losses"] + int(not result["won"])}
"""


class TrackSeason(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.seed = Path(tmp.name).resolve()
        for key, codes, picked in [('a', [STATIC, LEARNER], 1),
                                   ('b', [STATIC.replace('19', '20')], 1),
                                   ('c', [STATIC, LEARNER], 2)]:
            study = entries.studio.Study(key, cls.seed)
            for i, code in enumerate(codes):
                study.call(f'code{i}', 'submit_strategy', dict(code=code, note='临时试赛'))
            run = study.call('run', 'run_experiment',
                             dict(version=picked, scenario='probability', batch=1, games=100))
            if run['status'] != 'done':
                raise AssertionError(run)
            study.call('freeze', 'finalize_strategy', dict(version=picked, experiment=run['experiment']))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.projects = shutil.copytree(self.seed, root / 'projects')
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(host, 'PROJECTS', self.projects))
        stack.enter_context(patch.object(league, 'RUNS', root / 'runs'))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def test_two_entries_and_lane_balance(self):
        path = host.main(['play', FIXED, 'first', 'a', 'b', '--games', '100'])
        self.assertEqual(path, host.location(FIXED, 'first') / 'index.html')
        self.assertTrue(path.is_file())
        self.assertFalse(list(league.RUNS.glob('*/commitment.json')))
        info = host.main(['verify', FIXED, 'first', '--replay'])
        self.assertEqual(len(info['rows']), 2)
        self.assertIsNone(info['previous'])
        for row in info['rows']:
            self.assertEqual((row['track'], row['mode'], row['version']), (FIXED, 'static', 1))
            self.assertEqual(row['games'], 200)
            self.assertEqual([r['kind'] for r in row['results']], ['hidden', 'hidden'])
            self.assertEqual(row['wins'], sum(r['wins'] for r in row['results']))
            for r in row['results']:
                self.assertTrue(0 <= r['firstWins'] <= 50 and 0 <= r['secondWins'] <= 50)
        info['rows'][0]['track'] = ADAPTIVE
        season.dump(path.parent / 'standings.json', info)
        with self.assertRaisesRegex(ValueError, '榜单'):
            host.main(['verify', FIXED, 'first'])

    def test_adaptive_resume_independent_of_studio(self):
        host.main(['play', ADAPTIVE, 'second', 'c', '--seal-only'])
        p = host.location(ADAPTIVE, 'second')
        self.assertIsNone(season.run(p, stop=13))
        self.assertFalse((p / 'standings.json').exists())
        shutil.rmtree(self.projects)
        host.main(['resume', ADAPTIVE, 'second'])
        info = host.main(['verify', ADAPTIVE, 'second', '--replay'])
        row = info['rows'][0]
        self.assertEqual((row['track'], row['mode'], row['version']), (ADAPTIVE, 'adaptive', 2))
        self.assertEqual(row['games'], 200)
        with entries.readonly(p / 'match-0-0.sqlite') as db:
            runtime = json.loads(entries.lab.head(db)[0])['runtime']
            self.assertEqual(runtime['actors'][0]['kind'], 'adaptive')
        self.assertEqual(info, host.main(['verify', ADAPTIVE, 'second']))

    def test_mixed_missing_and_false_declaration(self):
        entries.studio.Study('draft', self.projects)
        for track, ids in [(FIXED, ['a','c']), (ADAPTIVE, ['a']), (FIXED, ['draft']),
                           (ADAPTIVE, ['c','c']), (FIXED, ['../b'])]:
            with self.assertRaises(ValueError):
                host.main(['play', track, 'refused', *ids])
            self.assertFalse(host.location(track, 'refused').exists())
        with contextlib.closing(sqlite3.connect(self.projects/'c'/'study.sqlite')) as db, db:
            db.execute("UPDATE versions SET mode='static' WHERE v=2")
        for track in (FIXED, ADAPTIVE):
            with self.assertRaises(ValueError):
                host.main(['play', track, 'refused', 'c'])
            self.assertFalse(host.location(track, 'refused').exists())

    def test_generic_or_relabelled_season_rejected(self):
        folder = host.location(FIXED, 'mixed')
        league.start(folder, ['a'], [], 100, None, projects=self.projects)
        season.verify(folder)
        for cmd in ('resume', 'verify'):
            with self.assertRaisesRegex(ValueError, '通用联赛'):
                host.main([cmd, FIXED, 'mixed'])
        entry, raw = entries.frozen('c', self.projects)
        forged = dict(entry, track=FIXED, mode='static')
        folder = host.location(FIXED, 'forged')
        season.make_plan(folder, [(forged, raw)], 100)
        with self.assertRaisesRegex(ValueError, 'adaptive'):
            host.main(['resume', FIXED, 'forged'])
        self.assertFalse((folder / 'match-0-0.sqlite').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
