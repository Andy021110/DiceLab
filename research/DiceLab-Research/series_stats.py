"""Series-level estimates for DiceLab's independent 64-game benchmarks.

Inputs are completed studio.summary records from one project. The caller verifies
the underlying experiment ledgers. Here we check the comparison keys and block
counts. Nothing in a single 64-game trajectory is treated as independent noise.
"""
import json
import math
from pathlib import Path
from statistics import stdev

_HERE = Path(__file__).resolve().parent
_PROFILES = json.loads((_HERE / 'benchmark_profiles.json').read_bytes())
_FOCUS = json.loads((_HERE.parent / 'Benchmark' / 'protocol.json').read_bytes())['focus']
_OVERALL = (1, 64)
_WINDOWS = tuple((i, i+3) for i in range(1, 65, 4))
# Two-sided 95% Student t critical values, indexed by sample size (df = n-1).
_T95 = {16: 2.13144954555977, 64: 1.99834054252074, 256: 1.96931056984987}
_CAVEAT = ('只有一场或场间样本方差为零时，无法据此估计区间，返回 null。'
           '各区间只描述指定陪练、窗口和固定场数，未校正多次比较或反复试到显著。'
           '优先看预设窗口 focus，曲线仅供探索。')


def _require(valid, message):
    if not valid:
        raise ValueError(message)


def _validate(scenario, results):
    _require(isinstance(scenario, str) and scenario in _PROFILES, '请选择 A 至 F 组的公开陪练')
    _require(isinstance(results, (list, tuple)) and len(results) in (1, *_T95),
             '需要 1、16、64 或 256 场完整记录')
    version, previous = None, 0
    for row in results:
        _require(isinstance(row, dict) and row.get('scenario') == scenario
                 and row.get('verified') is True and row.get('status', 'done') == 'done',
                 '只能统计同一场景下已完成且已校验的实验')
        v, batch = row.get('version'), row.get('batch')
        _require(type(v) is int and 1 <= v <= 999999 and version in (None, v),
                 '每一组实验必须对应同一有效版本')
        _require(type(batch) is int and previous < batch <= 99999, '批次号须合法、严格递增且不重复')
        version, previous = v, batch
        blocks = row.get('blocks')
        _require(type(row.get('games')) is int and row['games'] == 64
                 and isinstance(blocks, list) and len(blocks) == 16,
                 '每场应有 64 局，按每 4 局一段记录')
        for b in blocks:
            _require(isinstance(b, list) and len(b) == 4 and all(type(x) is int for x in b)
                     and b[0] == 4 and 0 <= b[1] <= 4 and 0 <= b[2] <= b[3] <= 4,
                     '分段计数不合法')
        _require(type(row.get('wins')) is int and sum(b[1] for b in blocks) == row['wins'],
                 '分段胜局之和与总胜局不符')
    return version


def _wins(rows, a, b):
    """One datum per series for inclusive, block-aligned rounds [a, b]."""
    _require(1 <= a <= b <= 64 and a % 4 == 1 and b % 4 == 0, '统计窗口须与 4 局分段对齐')
    return [sum(block[1] for block in r['blocks'][(a-1)//4:b//4]) for r in rows]


def _interval(counts, width, lower):
    n = len(counts)
    if n == 1 or max(counts) == min(counts):
        return None
    # Equal width per series. Compute dispersion on unrounded integer counts.
    center = 100 * sum(counts) / (n * width)
    half = _T95[n] * stdev(counts) * 100 / (width * math.sqrt(n))
    return [round(max(lower, center-half), 4), round(min(100.0, center+half), 4)]


def summarize(scenario, results):
    """Aggregate independent matches of a single version. Percentages use 0–100."""
    version = _validate(scenario, results)

    def point(a, b):
        counts = _wins(results, a, b)
        games = (b-a+1) * len(results)
        wins = sum(counts)
        return dict(rounds=[a, b], games=games, wins=wins, win_pct=round(100*wins/games, 4),
                    ci95_pct=_interval(counts, b-a+1, 0.0))

    return dict(scenario=scenario, version=version, series=len(results),
                games_per_version=64*len(results), overall=point(*_OVERALL),
                focus=point(*_FOCUS[scenario[0].upper()]),
                curve=[point(*window) for window in _WINDOWS],
                method='按独立整场统计胜率（%），双侧 Student t 近似 95% 区间。',
                caveat=_CAVEAT)


def compare(scenario, baseline, candidate):
    """Compare two versions on an identical ordered set of batches."""
    first = _validate(scenario, baseline)
    second = _validate(scenario, candidate)
    _require(first != second, '对照版和候选版须为不同版本')
    _require([r['batch'] for r in baseline] == [r['batch'] for r in candidate],
             '两版的批次号和场数必须完全一致')

    def point(a, b, *, compact=False):
        before, after = _wins(baseline, a, b), _wins(candidate, a, b)
        old, new = sum(before), sum(after)
        games = (b-a+1) * len(baseline)
        out = dict(rounds=[a, b], baseline_pct=round(100*old/games, 4),
                   candidate_pct=round(100*new/games, 4), delta_pp=round(100*(new-old)/games, 4))
        if compact:
            return out
        diffs = [y-x for x, y in zip(before, after)]
        ci = _interval(diffs, b-a+1, -100.0)
        # Require the reported interval to exclude zero, even after display rounding.
        verdict = 'inconclusive'
        if ci and ci[0] > 0:
            verdict = 'higher'
        elif ci and ci[1] < 0:
            verdict = 'lower'
        out.update(games_per_version=games, baseline_wins=old, candidate_wins=new,
                   ci95_pp=ci, ahead=sum(d > 0 for d in diffs), tied=diffs.count(0),
                   behind=sum(d < 0 for d in diffs), verdict=verdict)
        return out

    return dict(scenario=scenario, baseline_version=first, candidate_version=second,
                series=len(baseline), games_per_version=64*len(baseline),
                overall=point(*_OVERALL), focus=point(*_FOCUS[scenario[0].upper()]),
                curve=[point(*window, compact=True) for window in _WINDOWS],
                method='按同批次整场配对，候选胜率减对照胜率（百分点），双侧配对 Student t 近似 95% 区间。',
                caveat=_CAVEAT)
