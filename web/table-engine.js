// Five dice per seat. Seat zero opens. Histories contain bids only, never the final 0.
(() => {
  'use strict';
  const face = a => (a - 1) % 6 + 1;
  const wild = h => !h.some(a => face(a) === 1);

  function checkHand(hand) {
    if (!Array.isArray(hand) || hand.length !== 5) throw RangeError('每人必须有五颗骰子');
    for (const v of hand) {
      if (!Number.isInteger(v) || v < 1 || v > 6) throw RangeError('骰子点数应为 1 到 6');
    }
  }

  function lastBid(n, h) {
    if (!Number.isInteger(n) || n < 2 || n > 6) throw RangeError('每桌 2 到 6 人');
    if (!Array.isArray(h)) throw TypeError('缺少叫骰历史');
    let last = 6 * n; // First bid is at least n+1 dice.
    for (const a of h) {
      if (!Number.isInteger(a) || a <= last || a > n * 30) throw RangeError('叫骰顺序或数量无效');
      last = a;
    }
    return last;
  }

  function legal(n, h) {
    const first = lastBid(n, h) + 1;
    const moves = h.length ? [0] : [];
    for (let a = first; a <= n * 30; a++) moves.push(a);
    return moves;
  }

  // P(X >= k) for the hidden dice under the fair, independent dice prior.
  // Each non-1 face has two matching outcomes while 1 is wild, one otherwise.
  function tails(total, p) {
    const t = new Float64Array(total + 1);
    t[0] = 1;
    for (let i = 1; i <= total; i++) {
      for (let k = i; k > 0; k--) t[k] = p * t[k - 1] + (1 - p) * t[k];
    }
    return t;
  }
  const odds = {};
  for (let n = 2; n <= 6; n++) {
    odds[n] = [tails(5 * (n - 1), 1 / 6), tails(5 * (n - 1), 2 / 6)];
  }

  // Matches dicelab.game.heuristic. No access to other hands or the full game.
  function choose(n, hand, h, threshold = .5) {
    const last = lastBid(n, h);
    checkHand(hand);
    if (!Number.isFinite(threshold) || threshold < 0 || threshold > 1) {
      throw RangeError('开骰门槛应在 0 到 1 之间');
    }
    const counts = Array(7).fill(0);
    for (const v of hand) counts[v]++;
    const active = wild(h);
    function probability(a) {
      const f = face(a), extra = active && f !== 1;
      const need = Math.ceil(a / 6) - counts[f] - (extra ? counts[1] : 0);
      return odds[n][+extra][Math.max(0, need)] || 0;
    }
    if (h.length && (last === n * 30 || probability(last) < threshold)) return 0;
    let best = last + 1, score = -1;
    for (let a = best; a <= n * 30; a++) {
      const p = probability(a);
      if (p > score) { best = a; score = p; }
    }
    return best;
  }

  function settle(hands, h) {
    const n = hands.length, last = lastBid(n, h);
    if (!h.length) throw RangeError('开局不能直接开骰');
    const f = face(last), active = wild(h);
    let count = 0;
    for (const hand of hands) {
      checkHand(hand);
      for (const v of hand) if (v === f || (v === 1 && active)) count++;
    }
    const caller = h.length % n, bidder = (h.length - 1) % n;
    const winner = count >= Math.ceil(last / 6) ? bidder : caller;
    const loser = winner === bidder ? caller : bidder;
    const rewards = Array(n).fill(0);
    rewards[winner] = 1;
    rewards[loser] = -1;
    return {winner, loser, caller, bidder, count, rewards};
  }

  window.DiceTable = Object.freeze({ legal, wild, choose, settle });
})();
