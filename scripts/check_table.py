"""Run from any directory with Python and Node. No browser or training needed."""
import gzip
import json
from pathlib import Path
import random
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
from dicelab.game import Game, Rules, heuristic


def case(n, hands, bids, thresholds, recorded=None):
    game = Game(Rules(players=n, min_bid=n + 1), hands)
    advice, flags = [], []
    for step, action in enumerate([*bids, 0]):
        obs = game.observe()
        advice.append(heuristic(obs, game.rules, thresholds[step % n]))
        flags.append(obs[3])
        game.step(action)
    if recorded is not None:
        assert game.rewards == recorded
        assert advice == [*bids, 0]
    result = dict(
        caller=game.seat, bidder=(game.seat - 1) % n, count=game.count,
        winner=game.rewards.index(1), loser=game.rewards.index(-1), rewards=game.rewards,
    )
    return dict(hands=hands, bids=bids, thresholds=thresholds, advice=advice, flags=flags, result=result)


def fixtures():
    rng = random.Random(42711)
    legal = {}
    cases = []
    for n in range(2, 7):
        r = Rules(players=n, min_bid=n + 1)
        # A legal suffix is determined by the last bid alone.
        legal[n] = {0: r.legal(())}
        legal[n].update({a: r.legal((a,)) for a in r.legal(())})
        thresholds = [.5] * n
        start, end = r.legal(())[0], r.legal(())[-1]
        mixed = [[1, 2, 3, 4, 5]] * n
        for hands, bids in [
            (mixed, [start + 4]),           # 1 and 5 both count
            (mixed, [start, start + 4]),    # 1 turned off
            ([[1] * 5] * n, [start]),      # no double counting
            ([[6] * 5] * n, [end]),        # exact maximum, bidder wins
            ([[2] * 5] * n, [end]),        # mandatory challenge, caller wins
            (mixed, list(r.legal(()))),    # longest path, seats wrap around
        ]:
            cases.append(case(n, hands, bids, thresholds))
        # Include arbitrary human bids, including those no threshold policy picks.
        for _ in range(200):
            hands = Game(r, rng=rng).hands
            bids = sorted(rng.sample(r.legal(()), rng.randint(1, 12)))
            limits = [rng.choice([0, .15, .23, .5, .69, 1]) for _ in range(n)]
            cases.append(case(n, hands, bids, limits))

    folder = ROOT / 'results' / 'multiplayer'
    rows = json.loads((folder / 'summary.json').read_text())['rows']
    by_n = {row['players']: row['thresholds'] for row in rows}
    n_reference = len(cases)
    with gzip.open(folder / 'tables.jsonl.gz', 'rt') as trace:
        for line in trace:
            n, _, shift, hands, bids, rewards = json.loads(line)
            # The archive rotates rewards back into policy order after moving seats.
            limits = [by_n[n][(i + shift) % n] for i in range(n)]
            recorded = [rewards[(i + shift) % n] for i in range(n)]
            cases.append(case(n, hands, bids, limits, recorded))
    assert len(cases) - n_reference == sum(row['games'] for row in rows) == 5400
    return dict(legal=legal, cases=cases)


NODE = r"""
'use strict';
global.window = global;
const assert = require('node:assert/strict');
require(process.argv[1]);
const t = window.DiceTable;
const {legal, cases} = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
let decisions = 0;
for (let n = 2; n <= 6; n++) {
  assert.deepEqual(t.legal(n, []), legal[n][0]);
  for (const bid of legal[n][0]) {
    assert.deepEqual(t.legal(n, [bid]), legal[n][bid]);
  }
  const hand = [1, 2, 3, 4, 5], min = n * 6 + 1;
  for (const h of [[0], [min - 1], [n * 30 + 1], [min, min], [min + 1, min], [min, 0]]) {
    assert.throws(() => t.legal(n, h));
  }
  assert.throws(() => t.choose(n, [0, 1, 2, 3, 4], []));
  assert.throws(() => t.choose(n, hand, [], NaN));
  assert.throws(() => t.settle(Array(n).fill(hand), []));
}
for (const {hands, bids, thresholds, advice, flags, result} of cases) {
  const n = hands.length;
  hands.forEach(a => Object.freeze(a));
  Object.freeze(hands);
  for (let i = 0; i <= bids.length; i++) {
    const h = Object.freeze(bids.slice(0, i)), seat = i % n;
    assert.equal(t.wild(h), flags[i]);
    assert.deepEqual(t.legal(n,h), legal[n][i ? bids[i - 1] : 0]);
    const threshold = thresholds[seat] === .5 ? undefined : thresholds[seat];
    const a = t.choose(n, hands[seat], h, threshold);
    assert.equal(a, advice[i], JSON.stringify({n, hand:hands[seat], h, threshold, a, expected:advice[i]}));
    decisions++;
  }
  assert.deepEqual(t.settle(hands, Object.freeze(bids)), result);
}
console.log('PASS 2–6 seats,', cases.length, 'games (5,400 archived),', decisions, 'policy decisions');
"""

if __name__ == '__main__':
    subprocess.run(['node', '-e', NODE, str(ROOT / 'web' / 'table-engine.js')],
                   input=json.dumps(fixtures()), text=True, check=True)
