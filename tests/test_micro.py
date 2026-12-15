"""Tiny-game tests. No samples from the five-die models are needed."""
from fractions import Fraction

import numpy as np
import pytest

from dicelab.micro import Game, MODES, SequenceForm, cfr, exact_certificate, hidden_rule


def test_game_edges_and_challenge():
    g = Game(3)
    assert g.n == 64
    assert len(g.action) == 126
    assert np.array_equal(g.action[g.parent == 0], [1, 2, 3, 4, 5, 6])
    assert np.array_equal(g.action[g.parent == 63], [0])
    # Challenger holds 1, rival holds 2. One 3 is true while 1 is wild.
    assert g.payoff[(1 << 2) - 1, 0, 1] == -1
    # An earlier bid of one 1 permanently disables the wild.
    assert g.payoff[(1 | (1 << 2)) - 1, 0, 1] == 1
    always = Game(3, 'always')
    assert always.payoff[(1 | (1 << 2)) - 1, 0, 1] == -1
    # Bid of two 1s with a single 1 present. Never double count the wild.
    assert always.payoff[(1 << 3)-1, 0, 1] == 1
    with pytest.raises(ValueError):
        Game(6)


@pytest.mark.parametrize('mode', MODES)
def test_exact_information_set_best_response(mode):
    g, lp = Game(3, mode), SequenceForm(3, mode)
    random = np.random.default_rng(23)
    for p in [g.uniform, g.normalize(random.exponential(size=g.shape))]:
        scores = g.evaluate(p)
        assert lp.check(g, p, scores) < 1e-9
        for seat in (0, 1):
            value, reply = g.best_response(p, seat)
            ours = g.actor[g.parent] == seat
            assert set(np.unique(reply[ours])) <= {0., 1.}
            np.testing.assert_allclose(np.add.reduceat(reply, g.start, axis=0), 1)
            np.testing.assert_array_equal(reply[~ours], p[~ours])
            assert np.isclose(g.evaluate(reply)['first_value'], value * (1-2*seat))


@pytest.mark.parametrize('mode,expected', [('cancel', Fraction(1,3)),
                                           ('always', Fraction(1,3)),
                                           ('none', Fraction(-1,9))])
def test_certificate(mode, expected):
    lp = SequenceForm(3, mode)
    first, x = lp.solve(0)
    second, y = lp.solve(1)
    assert abs(first + second) < 1e-10
    assert exact_certificate(lp.A, *lp.E, x, y, 3) == expected
    x[0] = 0.5
    with pytest.raises(ArithmeticError):
        exact_certificate(lp.A, *lp.E, x, y, 3)


def test_cfr_decreases_exploitability():
    g = Game(3)
    p, trace = cfr(g, 100)
    assert trace[-1]['exploitability'] < 0.05 < trace[0]['exploitability']
    assert -trace[-1]['second_br'] <= 1/3 <= trace[-1]['first_br']
    np.testing.assert_allclose(np.add.reduceat(p, g.start, axis=0), 1.)
    # For two faces, bidding two 2s immediately wins against every die.
    tiny = Game(2)
    assert tiny.best_response(tiny.uniform, 0)[0] == 1


def test_hidden_rule_certificate(tmp_path):
    assert hidden_rule(4, 0, tmp_path)['guaranteed_win'] == '1/2'
    assert hidden_rule(4, 1, tmp_path)['guaranteed_win'] == '15/32'
