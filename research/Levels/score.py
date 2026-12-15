"""Grade all sixteen table players against the same five fixed opponents."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parent
old = root.parent / 'Coach-Holdout'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
actors = [
    'full-17', 'two-17', 'last-17', 'full-29', 'two-29', 'last-29',
    'full-43', 'two-43', 'last-43', 'full-17-s100', 'full-17-s400', 'full-17-s1200',
    'coach-net', 'coach-guard', 'v2-read', 'v2-scout',
]


def main():
    if not __debug__:
        raise RuntimeError('Run without -O')
    assert sha(old/'scores.json') == 'c1150ea15f0d8aaa3145321a2071a5ae7f4f1c62700c80ba3554045723b91148'
    panel = json.loads((old/'scores.json').read_text())
    assert sha(old/'freeze.json') == panel['seal']
    assert sha(old/'runs.json') == panel['runManifest']
    seal = json.loads((old/'freeze.json').read_text())
    assert sha(old/'verify.py') == seal['hashes']['verify.py']
    assert sha(root.parents[1]/'web/transfer.js') == seal['updateHash']
    runs = json.loads((old/'runs.json').read_text())['hashes']
    spec = importlib.util.spec_from_file_location('panel_verify', old/'verify.py')
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    games = len(check.OPP) * check.SERIES * check.SIZE
    rows = []
    for actor in actors:
        recorded = actor in panel['rows']
        file = 'runs/' + actor + '.csv.gz'
        path = (old if recorded else root) / file
        if recorded:
            assert sha(path) == runs[file]
        wins = check.audit(actor, path)
        totals = {}
        for group in ['all'] + check.OPP:
            groups = check.OPP if group == 'all' else [group]
            counts = [sum(wins[s][i] for s in groups) for i in range(check.SERIES)]
            rates = [value / (len(groups) * check.SIZE) for value in counts]
            pct, lo, hi = check.interval(rates)
            if recorded:
                row = panel['rows'][actor][group]
                assert row['pct'] == [pct, lo, hi] and row['wins'] == sum(counts)
            totals[group] = dict(pct=pct, lo=lo, hi=hi, wins=sum(counts), games=check.SIZE*check.SERIES*len(groups))
        rows.append(dict(id=actor.replace('v2-', 'coach-'), source=actor,
                         **totals.pop('all'), opponents=totals))
    assert len({r['id'] for r in rows}) == len(actors)
    assert all(r['games'] == games for r in rows)
    rows.sort(key=lambda r: (r['wins'], r['id']))
    data = dict(seed=check.SEED, series=check.SERIES, size=check.SIZE, fixtures=check.OPP,
                gamesPerActor=games, total=len(rows)*games, additional=10*games,
                holdoutSHA256=sha(old/'scores.json'), rows=rows)
    summary = (json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode()
    dest = root/'scores.json'
    if dest.exists():
        assert dest.read_bytes() == summary
    else:
        with dest.open('xb') as f:
            f.write(summary)
    print('Verified',data['total'],'games. SHA-256',sha(dest))
    for row in rows:
        print(row['id'],row['pct'],row['lo'],row['hi'])


if __name__ == '__main__':
    main()
