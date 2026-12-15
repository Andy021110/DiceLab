"""Offline conditional, paired action-value audit for a frozen 2x5 DiceLab policy.

See docs/bluff.md for the prospective estimand. No training depends on this file.
"""
import argparse
from collections import defaultdict
import csv
import hashlib
from itertools import combinations_with_replacement
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
import torch

from .policy import infer_numpy, load_policy


# Index every ordered hand's multiplicity; 252 hand types, not equally likely.
HANDS = np.array([np.bincount(roll, minlength=6)
                  for roll in combinations_with_replacement(range(6), 5)])
PRIOR = np.array([120 // math.prod(math.factorial(x) for x in h)
                  for h in HANDS], float) / 6**5
THRESHOLDS = (.10, .25, .40)
EPS = 1e-10


def support(hand, wild):
    """Effective face counts. A bid on 1 itself must never double-count ones."""
    result = hand.copy()
    if wild:
        result[..., 1:] += result[..., :1]
    return result


SUPPORT = np.stack([support(HANDS, False), support(HANDS, True)])
# Joint indicators for all faces and all possible requirements.
TAIL = (SUPPORT[:, :, :, None] >= np.arange(6)).astype(float).reshape(2, 252, -1)
FACE = (np.arange(1, 61) - 1) % 6
QUANTITY = (np.arange(1, 61) - 1) // 6 + 1


def wild_on(h):
    return not any(a % 6 == 1 for a in h)


def probabilities(own, posterior, wild):
    """Vector of P(bid true | own hand, history) in index order 1..60."""
    # np.einsum avoids a multi-threaded BLAS call at every node.
    tail = np.einsum('i,ij->j', posterior, TAIL[int(wild)]).reshape(6, 6)
    required = QUANTITY - support(own, wild)[FACE]
    p = tail[FACE, required.clip(0, 5)]
    p[required > 5] = 0.0
    # Keep exact zero/one when known deterministically.
    p[required <= 0] = 1.0
    return p.clip(0., 1.)


def succeeds(hands, h):
    q, f = divmod(h[-1]-1, 6)
    return bool(support(hands.sum(0), wild_on(h))[f] >= q+1)


def normalized_probs(model, hands, histories, seats):
    p, _ = infer_numpy(model, hands, histories, seats)
    p = p.astype(np.float64)
    return p / p.sum(1, keepdims=True)


def play(model, hands, randoms, histories=None):
    """Sample to showdown, taking the first turn after each forced prefix.

    Returns histories excluding the challenge, and 0/1 for the winning seat.
    Uniforms are relative to the start of each continuation for common draws.
    """
    n = len(hands)
    hist = [() for _ in range(n)] if histories is None else list(histories)
    winners = np.full(n, -1, dtype=np.int8)
    active = np.arange(n)
    for k in range(49):
        hs = [hist[i] for i in active]
        seat = np.asarray([len(h) % 2 for h in hs])
        p = normalized_probs(model, hands[active, seat], hs, seat)
        cdf = p.cumsum(1)
        cdf[:, -1] = 1.
        acts = (randoms[active, k, None] >= cdf).sum(1)
        for i, a in zip(active, acts):
            if a == 0:
                caller = len(hist[i]) % 2
                winners[i] = 1-caller if succeeds(hands[i], hist[i]) else caller
            else:
                hist[i] += (int(a),)
        active = active[acts > 0]
        if len(active) == 0:
            return hist, winners
    raise RuntimeError("nonterminating game")


def history_likelihoods(model, histories, batch=12):
    """Evaluate each distinct observed public prefix for all 252 hands, once."""
    prefixes = defaultdict(set)
    for h in histories:
        # Final bid never affects a subsequent bid decision in this game.
        for t, action in enumerate(h[:-1]):
            prefixes[h[:t]].add(action)
    keys = list(prefixes)
    likelihoods = {}
    for i in range(0, len(keys), batch):
        group = keys[i:i+batch]
        hs = [h for h in group for _ in HANDS]
        seats = np.repeat([len(h) % 2 for h in group], len(HANDS))
        probs = normalized_probs(model, np.tile(HANDS, (len(group), 1)), hs, seats)
        for h, p in zip(group, probs.reshape(len(group), 252, 61)):
            for a in sorted(prefixes[h]):
                likelihoods[h, a] = p[:, a].copy()
    return likelihoods


def decision_rows(hands, histories, likelihoods):
    """Record only own information; update the other seat's posterior after each bid."""
    rows, sites = [], []
    for game, h in enumerate(histories):
        # beliefs[player] denotes distribution of the other hand.
        beliefs = [PRIOR, PRIOR]
        for t, a in enumerate(h):
            prefix = h[:t]
            seat = t % 2
            own = hands[game, seat]
            probs = probabilities(own, beliefs[seat], wild_on(prefix))
            start = prefix[-1] if prefix else 12
            if not (start < a <= 60):
                raise ValueError("illegal observed bid")
            best_p = probs[start:].max()
            safe = int(start + 1 + np.argmax(probs[start:] >= best_p - EPS))
            p = float(probs[a-1])
            safer = bool(best_p - p > EPS)
            row = dict(game=game, turn=t, seat=seat, bid=a, p=p, safe_bid=safe,
                       p_safe=float(probs[safe-1]), safer=safer,
                       p_call=float(1 - probs[start-1]) if t else None)
            rows.append(row)
            if safer and p < max(THRESHOLDS):
                sites.append((row, prefix, own, beliefs[seat]))
            if t+1 < len(h):
                b = beliefs[1-seat] * likelihoods[prefix, a]
                if b.sum() <= 0:
                    raise ValueError("observed a zero-likelihood bid")
                beliefs[1-seat] = b / b.sum()
    return rows, sites


def paired_continuations(model, sites, reps, rng):
    """For both interventions couple posterior hands and all future uniforms."""
    batch = max(1, 2048 // reps)
    for i in range(0, len(sites), batch):
        block = sites[i:i+batch]
        hands = np.empty((len(block), reps, 2, 6), dtype=int)
        for j, (row, prefix, own, belief) in enumerate(block):
            cdf = np.cumsum(belief)
            cdf[-1] = 1.
            u = (np.arange(reps) + rng.random(reps)) / reps
            opp = HANDS[np.searchsorted(cdf, u, side='right')]
            s = row['seat']
            hands[j, :, s] = own
            hands[j, :, 1-s] = opp
        hands = hands.reshape(-1, 2, 6)
        u = rng.random((len(hands), 49))
        for action, label in [('bid', 'chosen'), ('safe_bid', 'safe')]:
            prefixes = [prefix + (row[action],) for row, prefix, _, _ in block
                        for _ in range(reps)]
            history, winners = play(model, hands, u, prefixes)
            winners = winners.reshape(len(block), reps)
            for j, (row, prefix, _, _) in enumerate(block):
                won = winners[j] == row['seat']
                opened = np.array([len(h) == len(prefix)+1
                                   for h in history[j*reps:(j+1)*reps]])
                row[label+'_wins'] = int(won.sum())
                row[label+'_opened'] = int(opened.sum())
                row[label+'_won_when_opened'] = int((won & opened).sum())


def summarize(rows, games, reps, seed, resamples):
    """Node-weighted estimates. Resample complete natural games for uncertainty."""
    estimates = []
    for threshold in THRESHOLDS:
        subset = [r for r in rows if r['p'] < threshold and r['safer']]
        summary = dict(threshold=threshold, nodes=len(subset),
                       share=len(subset)/len(rows), games=len({r['game'] for r in subset}),
                       direct_nodes=sum(r['turn'] > 0 for r in subset))
        estimates.append(summary)
        if not subset:
            continue
        metric = lambda key: np.array([r[key] for r in subset], dtype=float)
        game = metric('game').astype(int)
        chosen = metric('chosen_wins')/reps
        safe = metric('safe_wins')/reps
        direct = metric('p_call')
        eligible = np.isfinite(direct)
        summary.update(chosen_win=float(chosen.mean()), safe_win=float(safe.mean()),
                       force_open_win=float(metric('p').mean()),
                       safe_force_open_win=float(metric('p_safe').mean()),
                       opponent_calls=float(metric('chosen_opened').mean()/reps),
                       direct_win=float(direct[eligible].mean()) if eligible.any() else None,
                       chosen_when_direct_legal=float(chosen[eligible].mean()) if eligible.any() else None)
        # Numerators and denominators of paired win-rate differences per cluster.
        delta = chosen-safe
        vs_direct = np.where(eligible, chosen-direct, 0.)
        totals = np.column_stack([np.bincount(game, weights=w, minlength=games)
                                  for w in (delta, np.ones(len(game)), vs_direct, eligible)])
        # Zero-candidate games do count in bootstrap samples.
        rng = np.random.default_rng(seed)
        bootstrap = []
        for i in range(0, resamples, 64):
            indexes = rng.integers(games, size=(min(64,resamples-i),games))
            bootstrap.append(totals[indexes].sum(1))
        bootstrap = np.vstack(bootstrap)
        for j, key in enumerate(('vs_safe', 'vs_direct')):
            num, den = totals[:, 2*j:2*j+2].sum(0)
            bsnum, bsden = bootstrap[:, 2*j:2*j+2].T
            valid = bsden > 0
            if not den:
                summary[key] = None
                continue
            ci = (np.quantile(bsnum[valid]/bsden[valid], [0.025, 0.975]).tolist()
                  if (totals[:,2*j+1]>0).sum() >= 2 and valid.any() else None)
            summary[key] = dict(delta=float(num/den), ci95=ci,
                                valid_resamples=int(valid.sum()))
    return estimates


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', default='results/full-17/final.pt')
    parser.add_argument('--out', default='results/bluff/full-17')
    parser.add_argument('--seed', type=int, default=7138201)
    parser.add_argument('--games', type=int, default=5000)
    parser.add_argument('--reps', type=int, default=64)
    parser.add_argument('--resamples', type=int, default=2000)
    args = parser.parse_args()
    if min(args.games, args.reps, args.resamples) < 1:
        parser.error("positive sample sizes required")
    start = time.perf_counter()
    torch.set_num_threads(1)
    model = load_policy(args.model)
    if model.config['mode'] != 'cancel' or model.config['min_bid'] != 3:
        parser.error("requires 2x5 cancel, min_bid=3")
    out = Path(args.out)
    out.mkdir(exist_ok=False, parents=True)
    rng = np.random.default_rng(args.seed)
    hands = rng.multinomial(5, [1/6]*6, (args.games,2))
    h, winners = play(model, hands, rng.random((args.games, 49)))
    with (out/'games.jsonl').open('w') as f:
        for i, bids in enumerate(h):
            print(json.dumps(dict(game=i, hands=hands[i].tolist(), bids=bids,
                                  winner=int(winners[i]))), file=f)
    likelihoods = history_likelihoods(model, h)
    rows, sites = decision_rows(hands, h, likelihoods)
    print('bids', len(rows), 'candidate branches', len(sites), flush=True)
    paired_continuations(model, sites, args.reps, rng)
    estimates = summarize(rows, args.games, args.reps, args.seed+1, args.resamples)
    with (out/'bids.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        writer.writeheader()
        writer.writerows(rows)
    doc = Path('docs/bluff.md')
    info = dict(args=vars(args), model_config=model.config, model_sha256=sha(args.model),
                source_sha256=sha(__file__), policy_sha256=sha(Path(__file__).with_name('policy.py')),
                protocol_sha256=sha(doc) if doc.exists() else None,
                bids=len(rows), first_player_win=float(np.mean(winners == 0)),
                primary_threshold=.25, estimates=estimates, runtime_s=time.perf_counter()-start,
                start_seat=0, python=sys.version, torch=str(torch.__version__), numpy=np.__version__)
    print(json.dumps(estimates[1], indent=2))
    (out/'summary.json').write_text(json.dumps(info, indent=2, allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
