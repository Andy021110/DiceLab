"""Tiny single-hand liar's dice. Vanilla simultaneous CFR vs a sequence-form LP.

Run from the DiceLab directory with python3 -m dicelab.micro. Every chance
outcome is enumerated. Never feed an opponent's die into a policy.
"""
import argparse
import csv
import datetime
import hashlib
import json
import platform
from fractions import Fraction
from pathlib import Path
from time import perf_counter

import numpy as np
import scipy
from scipy import sparse
from scipy.optimize import linprog

MODES = ('cancel', 'always', 'none')
LP_OPTIONS = dict(dual_feasibility_tolerance=1e-10, primal_feasibility_tolerance=1e-10)


class Game:
    """Edge-major tabular representation. Each policy row has one entry per own die."""

    def __init__(self, faces, mode='cancel'):
        # These limits prevent accidental allocation of a tree for the full game.
        if faces not in (2, 3, 4) or mode not in MODES:
            raise ValueError('Use two, three or four faces and cancel/always/none.')
        self.f, self.mode = faces, mode
        self.n = 1 << (2 * faces)
        # The binary expansion of h encodes every preceding bid, in ascending order.
        public = range(self.n)
        self.actor = np.array([bin(h).count('1') % 2 for h in public])
        last = np.array([int(h).bit_length() for h in public])
        # A challenge edge ends the hand. A raise edge leads to a unique child.
        self.parent, self.action = np.nonzero(
            np.c_[(last > 0), last[:, None] < np.arange(1, 2 * faces + 1)]
        )
        self.count = np.bincount(self.parent)
        self.start = self.count.cumsum() - self.count
        self.call = np.flatnonzero(self.action == 0)
        raise_edges = np.flatnonzero(self.action)
        children = self.parent[raise_edges] + (1 << (self.action[raise_edges] - 1))
        incoming = np.empty(self.n, dtype=int)
        incoming[children] = raise_edges
        # For each new bid k+1, the possible parent masks are precisely 0..2**k-1.
        self.blocks = []
        for k in range(2 * faces):
            i = 1 << k
            begin = self.start[i]
            end = self.start[2 * i] if 2 * i < self.n else len(self.parent)
            self.blocks.append((i, incoming[i:2*i], slice(begin, end), self.start[i:2*i] - begin))
        # Payoff on challenge, from the current player's perspective.
        q = 1 + (last[1:] - 1) // faces
        target = 1 + (last[1:] - 1) % faces
        wild = (np.arange(1, self.n) & (1 | (1 << faces))) == 0
        if mode != 'cancel':
            wild[:] = mode == 'always'
        dice = np.arange(1, faces + 1)
        match = ((target[:, None] == dice) | (wild[:, None] & (dice == 1))).astype(int)
        self.payoff = np.where(
            match[:, :, None] + match[:, None, :] >= q[:, None, None], -1., 1.)
        self.shape = (len(self.parent), faces)
        self.uniform = np.broadcast_to((1 / self.count[self.parent])[:, None], self.shape).copy()

    def normalize(self, mass):
        total = np.add.reduceat(mass, self.start, axis=0)[self.parent]
        return np.divide(mass, total, out=self.uniform.copy(), where=total > 0)

    def reaches(self, policy):
        """Each row excludes chance. Indices refer to the acting player at that node."""
        own = np.ones((self.n, self.f))
        opp = np.ones_like(own)
        for i, edges, _, _ in self.blocks:
            own[i:2*i] = opp[:i]
            opp[i:2*i] = own[:i] * policy[edges]
        return own, opp

    def continuation(self, policy):
        """Q[edge, own die, other die] is a value table, never a strategy."""
        q = np.empty(self.shape + (self.f,))
        q[self.call] = self.payoff
        for _, incoming, idx, offsets in reversed(self.blocks):
            values = np.add.reduceat(q[idx] * policy[idx, :, None], offsets, axis=0)
            q[incoming] = -values.transpose(0, 2, 1)
        return q

    def best_response(self, policy, seat):
        """One maximizing action per (history, OWN die) after averaging opponent dice."""
        _, opp = self.reaches(policy)
        v = np.empty((self.n, self.f, self.f))
        response = policy.copy()
        for h in reversed(range(self.n)):
            idx = slice(self.start[h], self.start[h] + self.count[h])
            actions = self.action[idx]
            values = np.empty((len(actions), self.f, self.f))
            if h:
                values[0] = self.payoff[h - 1]
            bids = actions[actions > 0]
            if len(bids):
                values[-len(bids):] = -v[h + (1 << (bids-1))].transpose(0, 2, 1)
            if self.actor[h] == seat:
                # A common normalizing constant drops out of argmax. A zero-reach
                # information set can select any action without affecting root value.
                choices = (values @ opp[h]).argmax(axis=0)
                response[idx] = 0
                response[self.start[h] + choices, np.arange(self.f)] = 1
            v[h] = (response[idx, :, None] * values).sum(axis=0)
        return float(v[0].mean() * (1 - 2 * seat)), response

    def evaluate(self, policy):
        root = slice(self.count[0])
        value = float((self.continuation(policy)[root] * policy[root, :, None]).sum(0).mean())
        first = self.best_response(policy, 0)[0]
        second = self.best_response(policy, 1)[0]
        return dict(first_value=value, first_br=first, second_br=second,
                    nash_conv=first+second, exploitability=(first+second)/2)


def cfr(game, iterations):
    """Simultaneous, untruncated cumulative regrets, own-reach-weighted average."""
    if iterations < 1:
        raise ValueError('iterations must be positive')
    trace = [dict(iteration=0, **game.evaluate(game.uniform))]
    regret = np.zeros(game.shape)
    strategy_sum = np.zeros_like(regret)
    checkpoints = {1, 10, 100, 300, 1000, 3000, iterations}
    for t in range(1, iterations + 1):
        policy = game.normalize(np.maximum(regret, 0.))
        own, opp = game.reaches(policy)
        strategy_sum += own[game.parent] * policy
        q = game.continuation(policy)
        cf = np.einsum('euv,ev->eu', q, opp[game.parent]) / game.f**2
        baseline = np.add.reduceat(policy * cf, game.start, axis=0)
        regret += cf - baseline[game.parent]
        if t in checkpoints or t % 10000 == 0:
            trace.append(dict(iteration=t, **game.evaluate(game.normalize(strategy_sum))))
    return game.normalize(strategy_sum), trace


class SequenceForm:
    """Independent tuple-history tree traversal and terminal rules, no bit masks for LP."""

    def __init__(self, faces, mode):
        if faces not in (2, 3, 4) or mode not in MODES:
            raise ValueError('Invalid tiny game')
        # flows[player][row] is a dictionary of sequence_id: coefficient.
        flows = [[{0: 1.}], [{0: 1.}]]
        self.sequences = [[None], [None]]
        payoff = {}
        moves = [(q, d) for q in (1, 2) for d in range(1, faces + 1)]

        # Each history has one flow constraint for every value of the actor's die.
        def traverse(history, sequences):
            turn = len(history) % 2
            rows = [{p: -1.} for p in sequences[turn]]
            flows[turn].extend(rows)

            def extend(move):
                result = []
                for die, row in enumerate(rows):
                    seq = len(self.sequences[turn])
                    row[seq] = 1.
                    result.append(seq)
                    self.sequences[turn].append((history, move, die, sequences[turn][die]))
                return result

            if history:
                # Issue a challenge. Independent scalar die-count rule.
                q, face = history[-1]
                one_called = any(d == 1 for _, d in history)
                wild = mode == 'always' or (mode == 'cancel' and not one_called)
                ends = list(sequences)
                ends[turn] = extend(None)
                for a, x in enumerate(ends[0], 1):
                    for b, y in enumerate(ends[1], 1):
                        actual = sum(d == face or (d == 1 and wild) for d in (a, b))
                        winner = turn if actual < q else (1 - turn)
                        payoff[x, y] = payoff.get((x, y), 0.) + (1 - 2 * winner) / faces**2
            for move in moves:
                if not history or move > history[-1]:
                    nxt = list(sequences)
                    nxt[turn] = extend(move)
                    traverse(history + (move,), nxt)

        traverse((), [[0] * faces, [0] * faces])
        self.E, self.b = [], []
        for p, rows in enumerate(flows):
            matrix = sparse.dok_matrix((len(rows), len(self.sequences[p])))
            for i, row in enumerate(rows):
                for col, value in row.items():
                    matrix[i, col] = value
            self.E.append(matrix.tocsr())
            self.b.append((np.arange(len(rows)) == 0).astype(float))
        ii, jj = zip(*payoff.keys())
        shape = (self.E[0].shape[1], self.E[1].shape[1])
        self.A = sparse.csr_matrix((list(payoff.values()), (ii, jj)), shape=shape)

    def solve(self, seat):
        """Maximize b_other^T z subject to E x=b, F^T z <= A^T x, x>=0."""
        E, b = self.E[seat], self.b[seat]
        F, d = self.E[1 - seat], self.b[1 - seat]
        A = self.A if seat == 0 else -self.A.T
        return security(A, E, b, F, d)

    def realize(self, game, policy):
        """Crosswalk between bitset policies and the LP's explicit bid tuples."""
        def encode(pair):
            return 0 if pair is None else (pair[0]-1) * game.f + pair[1]

        edge_map = {(int(h), int(a)): i for i, (h, a) in enumerate(zip(game.parent, game.action))}
        result = []
        for seat, seq in enumerate(self.sequences):
            x = np.ones(len(seq))
            for i, (history, move, die, parent) in enumerate(seq[1:], 1):
                h = sum(1 << (encode(pair)-1) for pair in history)
                edge = edge_map[h, encode(move)]
                x[i] = x[parent] * policy[edge, die]
            np.testing.assert_allclose(self.E[seat] @ x, self.b[seat], atol=1e-10)
            result.append(x)
        return result

    def check(self, game, policy, result):
        """Recompute a fixed policy's value and both best responses as LPs."""
        x, y = self.realize(game, policy)
        value = float(np.sum(x * (self.A @ y)))
        brs = []
        for i, c in enumerate((-self.A @ y, self.A.T @ x)):
            sol = linprog(c, A_eq=self.E[i], b_eq=self.b[i], method='highs', options=LP_OPTIONS)
            if not sol.success:
                raise ArithmeticError(sol.message)
            brs.append(-sol.fun)
        err = np.max(np.abs(np.array([value, *brs]) -
                            [result['first_value'], result['first_br'], result['second_br']]))
        if err > 1e-8:
            raise ArithmeticError('CF value / best response mismatch with independent LP')
        return float(err)


def security(A, E, b, F, d):
    """One player's maximin realization plan in a two-player sequence-form game."""
    n, m = E.shape[1], F.shape[0]
    sol = linprog(np.r_[np.zeros(n), -d],
                  A_ub=sparse.hstack([-A.T, F.T]), b_ub=np.zeros(A.shape[1]),
                  A_eq=sparse.hstack([E, sparse.csr_matrix((E.shape[0], m))]), b_eq=b,
                  bounds=[(0, None)] * n + [(None, None)] * m, method='highs', options=LP_OPTIONS)
    if not sol.success:
        raise ArithmeticError(sol.message)
    return -sol.fun, sol.x[:n]
def exact_certificate(A, E, F, x, y, faces):
    """Verify rational LP candidates using exact best-response arithmetic.

    E and F have one root row, with every other row setting the sum of the
    child sequences to its parent. Parents precede children, including when
    the informed player first selects an unobservable rule.
    """
    def rational_plan(matrix, plan):
        fractions = [Fraction(float(v)).limit_denominator(10**6) for v in plan]
        if min(fractions) < 0:
            raise ArithmeticError('Negative realization weight')
        rows = []
        for i, row in enumerate(matrix.tocsr()):
            pos = [int(j) for j, v in zip(row.indices, row.data) if v == 1]
            neg = [int(j) for j, v in zip(row.indices, row.data) if v == -1]
            if len(pos) + len(neg) != row.nnz or not pos or len(neg) != int(i > 0):
                raise ArithmeticError('Unexpected flow matrix')
            if sum(fractions[j] for j in pos) != (fractions[neg[0]] if neg else 1):
                raise ArithmeticError('Candidate plan violates flow')
            rows.append((pos, neg))
        return fractions, rows

    def optimize(rows, coeff, select):
        # Each decision maximizes or minimizes its *aggregated* payoff at an
        # information set, not a separate payoff for every private opponent die.
        for pos, neg in reversed(rows):
            best = select(coeff[j] for j in pos)
            if not neg:
                return best / faces**2
            coeff[neg[0]] += best

    X, ex = rational_plan(E, x)
    Y, fy = rational_plan(F, y)
    first = [Fraction()] * len(X)
    second = [Fraction()] * len(Y)
    nz = A.tocoo()
    for i, j, v in zip(nz.row, nz.col, nz.data):
        # Every terminal contributes +1 or -1 before chance weighting.
        scaled = v * faces**2
        if abs(scaled - round(scaled)) > 1e-10:
            raise ArithmeticError('Unexpected payoff denominator')
        first[i] += Y[j] * int(round(scaled))
        second[j] += X[i] * int(round(scaled))
    upper = optimize(ex, first, max)
    lower = optimize(fy, second, min)
    if lower != upper:
        raise ArithmeticError('Rational lower and upper values disagree')
    return lower


def hidden_rule(faces, seat, out):
    """A single strategy vs an opponent who selects and knows the wild rule.

    Only cancel and always are considered. Both have the same known-rule
    equilibrium value at each tested face count. No observation identifies
    the chosen rule except through the opponent's behavior.
    """
    rules = ('cancel', 'always')
    games = [SequenceForm(faces, rule) for rule in rules]
    E, b = games[0].E[seat], games[0].b[seat]
    F = games[0].E[1-seat]
    if games[0].sequences != games[1].sequences:
        raise ArithmeticError('Rule variants do not have shared information sets')
    # At the root the opponent divides unit mass between the possible rules.
    # Below it the opponent can adapt to that choice while our E stays shared.
    G = sparse.vstack([sparse.hstack([F[0]] * len(rules)),
                       sparse.block_diag([F[1:]] * len(rules))]).tocsr()
    d = (np.arange(G.shape[0]) == 0).astype(float)
    A = sparse.hstack([g.A if seat == 0 else -g.A.T for g in games]).tocsr()
    v, x = security(A, E, b, G, d)
    w, y = security(-A.T, G, d, E, b)
    exact = exact_certificate(A, E, G, x, y, faces)
    np.testing.assert_allclose([v, -w], float(exact), atol=1e-9, rtol=0.)
    np.savez_compressed(out / ('hidden_f%d_seat%d.npz' % (faces, seat)),
                        shared=x, informed=y)
    return dict(faces=faces, shared_seat=seat, rules=rules, value=str(exact),
                guaranteed_win=str((1 + exact)/2), duality_gap=float(abs(v+w)),
                adversary_rule_weights=y[::F.shape[1]].tolist())


def run(faces, mode, iterations, out):
    start = perf_counter()
    game = Game(faces, mode)
    lp = SequenceForm(faces, mode)
    eq0, x = lp.solve(0)
    eq1, y = lp.solve(1)
    exact = exact_certificate(lp.A, *lp.E, x, y, faces)
    np.testing.assert_allclose(eq0, float(exact), atol=1e-9, rtol=0.)
    gap = abs(eq0 + eq1)
    np.testing.assert_allclose([eq0, -eq1], np.sum(x * (lp.A @ y)), atol=1e-9, rtol=0.)
    policy, trace = cfr(game, iterations)
    last = trace[-1]
    delta = lp.check(game, policy, last)
    if not -last['second_br'] - 1e-9 <= eq0 <= last['first_br'] + 1e-9:
        raise ArithmeticError('LP equilibrium lies outside the best-response bounds')
    stem = 'f%d_%s' % (faces, mode)
    with (out / (stem + '.csv')).open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(last))
        writer.writeheader()
        writer.writerows(trace)
    np.savez_compressed(out / (stem + '.npz'), history=game.parent, action=game.action,
                        avg_policy=policy, lp_first=x, lp_second=y)
    return dict(faces=faces, mode=mode, information_sets=faces * game.n,
                lp_first_value=float(eq0), lp_first_win=float((1+eq0)/2), exact_value=str(exact),
                duality_gap=float(gap), lp_dp_max_error=delta,
                uniform_exploitability=trace[0]['exploitability'],
                **last, runtime_seconds=round(perf_counter()-start, 4))


def transfer(out):
    """Post hoc diagnostic: evaluate each frozen strategy pair under each other rule."""
    rows = []
    for faces in (3, 4):
        for target in MODES:
            game, lp = Game(faces, target), SequenceForm(faces, target)
            for source in MODES:
                with np.load(out / ('f%d_%s.npz' % (faces, source))) as file:
                    # Rule changes alter settlement, never the information-set ordering.
                    np.testing.assert_array_equal(file['history'], game.parent)
                    np.testing.assert_array_equal(file['action'], game.action)
                    policy = file['avg_policy']
                stats = game.evaluate(policy)
                err = lp.check(game, policy, stats)
                rows.append(dict(faces=faces, trained=source, evaluated=target,
                                 **stats, lp_dp_max_error=err))
    with (out / 'transfer.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=Path('results/micro'))
    parser.add_argument('--iterations', type=int, default=10000)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    summary = dict(algorithm='Vanilla simultaneous tabular CFR, reach-weighted average',
                   chance='exact enumeration', seed=None, hardware=platform.machine(),
                   created=datetime.datetime.now().astimezone().isoformat(),
                   python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                   sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), runs=[])
    for f in (3, 4):
        for mode in MODES:
            row = run(f, mode, args.iterations, args.out)
            summary['runs'].append(row)
            print(row, flush=True)
    transfer(args.out)
    summary['hidden_rule'] = [hidden_rule(f, s, args.out) for f in (3, 4) for s in (0, 1)]
    (args.out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')


if __name__ == '__main__':
    main()
