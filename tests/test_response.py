import unittest
import numpy as np
import torch
from dicelab.policy import Policy
from dicelab.response import forced_continuation, probs, solve, validate
from dicelab.bluff import HANDS,PRIOR,succeeds

class TestResponse(unittest.TestCase):
    def test_exact_vs_deals(self):
        torch.manual_seed(62)
        torch.set_num_threads(1)
        model=Policy('two')
        for h in [(17,), (13,18), (13,19), (60,)]:
            prior=PRIOR if len(h)==1 else PRIOR*probs(model,())[:,h[0]]
            reply=probs(model,h)
            got=forced_continuation(model,h,prior)
            for idx in [25,105,170]:
                hand=HANDS[idx]
                s=0.
                for i,other in enumerate(HANDS):
                    pair=np.array((hand,other))
                    for a in np.nonzero(reply[i])[0]:
                        win=(succeeds(pair,h) if a==0 else not succeeds(pair,h+(a,)))
                        if win:s+=prior[i]*reply[i,a]
                self.assertAlmostEqual(got[idx],s,places=10)
