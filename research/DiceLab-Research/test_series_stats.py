"""Offline tests for the independent-series MCP statistics. No service required."""
import json
import math
from pathlib import Path
import unittest

from series_stats import _T95, compare, summarize

ARCHIVE = Path(__file__).resolve().parent.parent / 'Benchmark'


def row(scenario, version, batch, wins):
    return dict(scenario=scenario, version=version, games=64, verified=True,
                batch=batch, wins=sum(wins), blocks=[[4, x, 0, 0] for x in wins])


def sample(version, counts, scenario='b-skipped'):
    return [row(scenario, version, i, [x]*16) for i, x in enumerate(counts, 1)]


class SeriesStatsTest(unittest.TestCase):
    def test_all_archived_trajectories(self):
        """Rebuild 4-game blocks from the independent public 18 × 256 tapes."""
        tapes = json.loads((ARCHIVE/'series.json').read_bytes())['tapes']
        archive = json.loads((ARCHIVE/'results.json').read_bytes())
        self.assertEqual(len(tapes), 18)
        for key, cases in tapes.items():
            def records(bit):
                output = []
                for idx, (_, bits, _) in enumerate(cases, 1):
                    blocks = [sum(bool(int(x) & bit) for x in bits[j:j+4]) for j in range(0, 64, 4)]
                    output.append(row(key, bit, idx, blocks))
                return output

            with self.subTest(scenario=key):
                old, new = records(1), records(2)
                actual = compare(key, old, new)
                single = summarize(key, new)
                self.assertEqual(actual['games_per_version'], 16384)
                self.assertEqual(single['series'], 256)
                for field, frozen in [('overall', 'all'), ('focus', 'focus')]:
                    a, e = actual[field], archive['entries'][key][frozen]
                    self.assertEqual(a['rounds'], [e['a'], e['b']])
                    self.assertEqual(a['rounds'], single[field]['rounds'])
                    self.assertAlmostEqual(a['delta_pp'], e['delta'][0], delta=.00011)
                    self.assertAlmostEqual(a['baseline_pct'], e['old'], delta=.00011)
                    self.assertAlmostEqual(a['candidate_pct'], e['current'], delta=.00011)
                    self.assertEqual(a['candidate_pct'], single[field]['win_pct'])
                    self.assertEqual(a['games_per_version'], e['games'])
                    self.assertEqual(a['ahead']+a['tied']+a['behind'], 256)
                    # The historical archive uses 1.96. New reports use t(255).
                    self.assertLessEqual(a['ci95_pp'][0], e['delta'][1]+.00011)
                    self.assertGreaterEqual(a['ci95_pp'][1], e['delta'][2]-.00011)
                if key == 'b-skipped':
                    a = actual['overall']
                    self.assertEqual((a['ahead'], a['tied'], a['behind']), (132, 32, 92))
                    self.assertEqual((a['baseline_wins'], a['candidate_wins']), (9977, 10214))
                    self.assertEqual(a['verdict'], 'higher')
                if key == 'e-wolf':
                    self.assertEqual(actual['overall']['verdict'], 'higher')
                    self.assertEqual(actual['focus']['verdict'], 'lower')
                    self.assertEqual(actual['focus']['rounds'], [21, 40])

    def test_single_series(self):
        before = sample(1, [0])
        after = sample(2, [4])
        single = summarize('b-skipped', after)
        self.assertEqual(single['overall']['win_pct'], 100)
        self.assertIsNone(single['overall']['ci95_pct'])
        report = compare('b-skipped', before, after)
        self.assertEqual(report['overall']['delta_pp'], 100)
        self.assertIsNone(report['overall']['ci95_pp'])
        self.assertEqual(report['overall']['verdict'], 'inconclusive')
        self.assertEqual(json.loads(json.dumps(report, allow_nan=False)), report)

    def test_no_variation_and_pairing(self):
        # Every paired difference is identical though standalone rates fluctuate.
        before = sample(1, [0, 3]*8)
        after = sample(2, [1, 4]*8)
        single = summarize('b-skipped', before)
        self.assertIsNotNone(single['focus']['ci95_pct'])
        self.assertIsNone(summarize('b-skipped', sample(1, [2]*16))['focus']['ci95_pct'])
        for values in ([1, 4]*8, [0, 3]*8):
            report = compare('b-skipped', before, sample(2, values))
            self.assertIsNone(report['focus']['ci95_pp'])
            self.assertEqual(report['focus']['verdict'], 'inconclusive')
        self.assertEqual(compare('b-skipped', before, after)['overall']['delta_pp'], 25)

    def test_ambiguous_and_bounds(self):
        for n in (16, 64, 256):
            before = sample(1, [2]*n)
            after = sample(2, [1, 3]*(n//2))
            a = compare('b-skipped', before, after)['overall']
            self.assertEqual(a['verdict'], 'inconclusive')
            self.assertEqual(a['delta_pp'], 0)
            # n/2 observations of +25 pp, n/2 of -25 pp. SE = 25 / sqrt(n-1).
            h = round(25 * _T95[n] / math.sqrt(n-1), 4)
            self.assertEqual(a['ci95_pp'], [-h, h])
        low, high = sample(1, [0]*15+[1]), sample(2, [4]*16)
        self.assertEqual(summarize('b-skipped', low)['overall']['ci95_pct'][0], 0)
        self.assertEqual(compare('b-skipped', low, high)['overall']['ci95_pp'][1], 100)
        self.assertEqual(compare('b-skipped', high, low)['overall']['ci95_pp'][0], -100)

    def test_recover_curve(self):
        before = [row('d-pace', 1, 1, [0]*16)]
        after = [row('d-pace', 2, 1, [0]*8+[1, 3]+[0]*6)]
        report = compare('d-pace', before, after)
        self.assertEqual(report['focus']['rounds'], [33, 40])
        self.assertEqual(report['focus']['delta_pp'], 50)
        self.assertEqual(report['overall']['delta_pp'], 6.25)
        points = report['curve']
        self.assertEqual(len(points), 16)
        self.assertEqual(points[8]['rounds'], [33, 36])
        self.assertEqual(points[9]['rounds'], [37, 40])
        self.assertEqual([r['delta_pp'] for r in points], [0]*8+[25, 75]+[0]*6)
        curve = summarize('d-pace', after)['curve']
        self.assertEqual([p['wins'] for p in curve], [0]*8+[1, 3]+[0]*6)

    def test_t_constants(self):
        # With odd degrees of freedom d, t = sqrt(d) tan(x) gives a density
        # proportional to cos(x) ** (d-1). Integrate by parts for a CDF check.
        for n, critical in _T95.items():
            def integral(x):
                value = x
                for k in range(2, n-1, 2):
                    value = (math.sin(x)*math.cos(x)**(k-1)+(k-1)*value)/k
                return value
            angle = math.atan(critical/math.sqrt(n-1))
            self.assertAlmostEqual(integral(angle)/integral(math.pi/2), .95, places=12)

    def test_disallow_invalid_pairing(self):
        before = sample(1, [1]*16)
        after = sample(2, [2]*16)
        for bad in (before, after[:1], after[::-1], [*after[:-1], after[-2]],
                    [*after[:-1], dict(after[-1], batch=17)]):
            with self.assertRaises(ValueError):
                compare('b-skipped', before, bad)
        with self.assertRaises(ValueError):
            summarize('b-other', sample(1, [1], 'b-other'))
        for length in [0, 2, 15, 32, 63, 255, 257]:
            with self.assertRaises(ValueError):
                summarize('b-skipped', sample(1, [1]*length))

    def test_disallow_inconsistent_summaries(self):
        rows = sample(1, [1]*16)
        for patch in (dict(scenario='d-pace'), dict(status='pending'), dict(verified=1),
                      dict(version=2), dict(version=True), dict(batch=100000),
                      dict(games=64.0), dict(wins=15), dict(blocks=[[4, 1, 1, 0]]*16),
                      dict(blocks=[[4, True, 0, 0]]*16), dict(blocks=[[4, 1, 0, 0]]*15)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                summarize('b-skipped', [*rows[:-1], dict(rows[-1], **patch)])


if __name__ == '__main__':
    unittest.main()
