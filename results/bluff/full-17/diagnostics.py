"""Post hoc splits and exact model probabilities. Run from the DiceLab root."""
from pathlib import Path
import sys
import json
import math
import csv
from collections import Counter
import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from dicelab.bluff import HANDS, PRIOR, normalized_probs, load_policy, sha


def inspect(path):
    summary = json.loads((path/'summary.json').read_text())
    args = summary['args']
    assert sha(args['model']) == summary['model_sha256']
    m = load_policy(args['model'])
    with (path/'bids.csv').open() as f:
        all_rows = list(csv.DictReader(f))
    bids = Counter(int(r['bid']) for r in all_rows if r['turn']=='0')
    # Independent check against the complete deal and action transcripts.
    games = [json.loads(line) for line in (path/'games.jsonl').read_text().splitlines()]
    assert len(games) == args['games']
    assert len(all_rows) == sum(len(g['bids']) for g in games) == summary['bids']
    assert all(g['game']==i and all(sum(dice)==5 for dice in g['hands'])
               for i,g in enumerate(games))
    assert Counter(g['bids'][0] for g in games) == bids
    assert [(int(r['game']),int(r['turn']),int(r['bid'])) for r in all_rows] == [
        (g['game'], t, bid) for g in games for t,bid in enumerate(g['bids'])]
    n = len(HANDS)
    opening = normalized_probs(m, HANDS, [()] * n, np.zeros(n, int))
    marginal = (PRIOR[:, None] * opening).sum(0)
    review = {}
    for a in [17, 18]:
        call = normalized_probs(m, HANDS, [(a,)] * n, np.ones(n, int))[:, 0]
        review[a] = dict(observed=bids[a], exact_p=marginal[a], exact_p_call=(PRIOR*call).sum(),
                         max_p_call=call.max())
    rows = []
    for r in all_rows:
        if r['safer']=='True' and float(r['p'])<.25:
            rows.append({k: v=='True' if k=='safer' else None if not v else
                        float(v) if k.startswith('p') else int(v) for k,v in r.items()})
    # Check that these opening candidates are exactly those with zero support.
    for a in (17,18):
        f = (a-1)%6
        unsupported = {g['game'] for g in games if g['bids'][0]==a and
                       g['hands'][0][0]+g['hands'][0][f]==0}
        observed = [r for r in rows if r['turn']==0 and r['bid']==a]
        assert {r['game'] for r in observed} == unsupported
        binomial = sum(math.comb(5,j)*(1/3)**j*(2/3)**(5-j) for j in range(3,6))
        assert abs(binomial-17/81)<1e-14
        assert all(abs(r['p']-binomial)<1e-12 for r in observed)
        review[a].update(unassisted_nodes=len(observed), forced_win_given_unassisted=binomial,
                         continuations=len(observed)*args['reps'],
                         immediate_challenges=sum(r['chosen_opened'] for r in observed))
    splits = {}
    for key, values in {
        'opening': [r for r in rows if not r['turn']],
        'later': [r for r in rows if r['turn']],
        'opening_3x5': [r for r in rows if not r['turn'] and r['bid']==17],
        'opening_3x6': [r for r in rows if not r['turn'] and r['bid']==18],
        'all_except_opening_3x5': [r for r in rows if r['turn'] or r['bid']!=17]
    }.items():
        if not values:
            continue
        # Only a single threshold per split. No multiple-testing correction.
        rng = np.random.default_rng(args['seed']+1)
        delta = np.array([r['chosen_wins']-r['safe_wins'] for r in values])/args['reps']
        game = np.array([r['game'] for r in values])
        by_game = np.stack([np.bincount(game, weights=w, minlength=args['games'])
                            for w in [delta,np.ones(len(delta))]], axis=1)
        draws = []
        for i in range(0, args['resamples'], 64):
            indices = rng.integers(args['games'], size=(min(64,args['resamples']-i), args['games']))
            draws.append(by_game[indices].sum(axis=1))
        num, den = np.vstack(draws).T
        ok = den>0
        ci = np.quantile(num[ok]/den[ok], [.025,.975]).tolist() if len(set(game))>1 else None
        splits[key] = dict(nodes=len(values), mean_p=np.mean([r['p'] for r in values]),
                           chosen_win=np.mean([r['chosen_wins'] for r in values])/args['reps'],
                           safe_win=np.mean([r['safe_wins'] for r in values])/args['reps'],
                           chosen_opened=sum(r['chosen_opened'] for r in values),
                           delta=delta.mean(), ci95=ci)
    return dict(model_sha256=summary['model_sha256'], rolls=args['games'],
                observed_bids=len(all_rows), record_check='passed',
                first_bid_counts=dict(bids), opens=review, splits=splits,
                bids_of_ones=sum(int(r['bid'])%6==1 for r in all_rows))


if __name__=='__main__':
    torch.set_num_threads(1)
    out = {d.name: inspect(d) for d in [HERE.parent/'pilot-full-17-step400', HERE]}
    (HERE/'diagnostics.json').write_text(json.dumps(out, indent=2)+'\n')
