"""Cross-check Bayesian enumeration, natural calibration and coupled replay."""
import math
import numpy as np
import torch

from dicelab import bluff as b
from dicelab.policy import Policy


def test_enumeration():
    assert b.HANDS.shape == (252, 6)
    assert np.all(b.HANDS.sum(1) == 5)
    assert np.isclose(b.PRIOR.sum(), 1)
    assert np.isclose(b.PRIOR.max()/b.PRIOR.min(), 120)
    hand = np.array([0, 2, 1, 1, 1, 0])
    for wild in [True, False]:
        all_bids = b.probabilities(hand, b.PRIOR, wild)
        for action in range(1, 61):
            q, face = divmod(action-1, 6)
            p = 1/3 if wild and face else 1/6
            n = max(0, q+1 - hand[face])
            exact = sum(math.comb(5,k)*p**k*(1-p)**(5-k) for k in range(n, 6))
            assert np.isclose(all_bids[action-1], exact)
    # With 2,2,3,4,5 and 1 wild, four fives need three matches from the opponent.
    assert np.isclose(b.probabilities(hand, b.PRIOR, True)[22], 17/81)


def test_cancel_and_challenge():
    hands = np.array([[2, 2, 0, 1, 0, 0], [1, 0, 1, 1, 1, 1]])
    assert b.succeeds(hands, (23,))
    assert b.succeeds(hands, (13,))
    assert not b.succeeds(hands, (13, 23))
    assert not b.succeeds(hands, (19,))
    assert b.probabilities(hands[0], b.PRIOR, True)[12] < 1


def test_information_set_uses_only_rival_likelihoods():
    histories = [(14, 15, 16, 17)]
    hands = np.array([[[0, 0, 2, 2, 1, 0], [1, 0, 0, 0, 3, 1]]])
    likelihoods = {
        ((), 14): np.where(b.HANDS[:, 1] >= 3, 1., .05),
        ((14,), 15): np.where(b.HANDS[:, 3] >= 2, .99, .01),
        ((14, 15), 16): np.where(b.HANDS[:, 4] >= 1, .04, .4),
    }
    rows, _ = b.decision_rows(hands, histories, likelihoods)
    posterior = b.PRIOR * likelihoods[(), 14] * likelihoods[(14, 15), 16]
    posterior /= posterior.sum()
    p = b.probabilities(hands[0,1], posterior, True)
    assert np.isclose(rows[-1]['p'], p[16])
    assert np.isclose(rows[-1]['p_call'], 1-p[15])
    assert rows[0]['p_call'] is None
    hands[0, 0] = [5, 0, 0, 0, 0, 0]
    other, _ = b.decision_rows(hands, histories, likelihoods)
    assert other[-1] == rows[-1]


def test_cross_check_trainer_showdown():
    from dicelab.arena import rollout
    rng = np.random.default_rng(723)
    with torch.random.fork_rng():
        torch.manual_seed(17)
        model = Policy().eval()
    n = 128
    hands = rng.multinomial(5, [1/6]*6, (n, 2))
    draws = rng.random((n, 49), dtype=np.float32)
    hs, winners = b.play(model, hands, draws)
    scores, ends = rollout(model, None, torch.tensor(hands).float(),
                           torch.zeros(n, dtype=torch.long), uniforms=torch.tensor(draws.T))
    assert np.array_equal(scores.numpy(), 1-2*winners)
    assert np.array_equal(ends.numpy(), [len(h)+1 for h in hs])
    # If both interventions are identical their sampled outcomes must match.
    row = dict(seat=0, bid=13, safe_bid=13)
    b.paired_continuations(model, [(row, (), hands[0,0], b.PRIOR)], 32, rng)
    assert row['safe_wins'] == row['chosen_wins']
    assert row['safe_opened'] == row['chosen_opened']


def test_no_candidates_and_cluster_bounds():
    none = dict(p=.9, safer=True)
    assert all(r['nodes']==0 for r in b.summarize([none], 1, 8, 245, 20))
    row = dict(p=.05, safer=True, p_safe=.6, turn=1, p_call=.8,
               chosen_wins=3, safe_wins=5, chosen_opened=4)
    rows = [dict(row, game=i) for i in range(3)]
    rows.append(dict(row, game=1, turn=0, p_call=None))
    summary = b.summarize(rows, 3, 8, 245, 25)[1]
    assert summary['nodes']==4 and summary['direct_nodes']==3
    assert summary['vs_safe']['ci95']==[-.25, -.25]
    assert np.isclose(summary['vs_direct']['delta'], 3/8 - .8)
