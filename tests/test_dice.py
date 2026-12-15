import itertools, random, json, subprocess, sys, tempfile, pathlib, unittest
import numpy as np
import torch
from dicelab.game import Rules,Game,heuristic
from dicelab.arena import rollout,deal,paired,rule
from dicelab.policy import Policy,infer_numpy,features

torch.set_num_threads(1)

class TestRules(unittest.TestCase):
    def test_bids(self):
        g=Game()
        for a in (0,12,61,-1):
            with self.assertRaises(ValueError):g.step(a)
        g.step(16)
        self.assertEqual(g.observe()[-1],(0,)+tuple(range(17,61)))
        g.step(19)
        self.assertFalse(g.observe()[3])
        g.step(60)
        self.assertEqual(g.observe()[-1],(0,))
        g.step(0)
        with self.assertRaises(ValueError):g.step(0)

    def test_wild(self):
        for mode,history,count in [('cancel',(23,),4),('cancel',(13,23),3),('cancel',(13,),1),
                                   ('always',(13,23),4),('always',(13,),1),('none',(23,),3)]:
            g=Game(Rules(mode=mode),[[1,3,5,5,6],[2,2,3,4,5]])
            for a in history:g.step(a)
            seat=g.seat
            res=g.step(0)
            self.assertEqual(count,g.count)
            self.assertEqual(res[seat],-1 if count>=g.rules.decode(history[-1])[0] else 1)

    def test_no_leak(self):
        model=Policy()
        g=Game(hands=[[1,2,3,4,4],[1]*5])
        h=Game(hands=[[1,2,3,4,4],[6]*5])
        for game in (g,h):
            game.step(15);game.step(18)
        self.assertEqual(g.observe(),h.observe())
        inputs=[game.observe() for game in (g,h)]
        ps,vs=infer_numpy(model,np.array([np.bincount(i[0],minlength=7)[1:] for i in inputs]),[i[2] for i in inputs],[i[1] for i in inputs])
        np.testing.assert_allclose(ps[0],ps[1],atol=1e-7)
        self.assertAlmostEqual(vs[0],vs[1],places=6)
        self.assertEqual(ps[0,1:19].sum(),0.)

    def test_history_scope(self):
        def encoded(seq,mode):
            bids=torch.zeros(1,60)
            bids[0,[a-1 for a in seq]]=1
            return features(torch.ones(1,6),bids,torch.zeros(1),'cancel',mode)[0]
        for mode in ('last','two','full'):
            self.assertEqual(torch.equal(encoded([14,18,20],mode),encoded([15,18,20],mode)),mode!='full')
            self.assertEqual(torch.equal(encoded([14,18,20],mode),encoded([14,17,20],mode)),mode=='last')
            self.assertFalse(torch.equal(encoded([13,18,20],mode),encoded([14,18,20],mode)))
    def test_independent_batched_referee(self):
        for mode in ('cancel','none','always'):
            for strategy in ['prob','random','blind']:
                gen=torch.Generator().manual_seed(301)
                n=500
                h=deal(n,'cpu',gen)
                u=torch.rand(49,n,generator=gen)
                seats=torch.arange(n)%2
                wins,lengths=rollout(strategy,strategy,h,seats,mode,uniforms=u)
                for i,hand in enumerate(h.tolist()):
                    r=Rules(mode=mode)
                    g=Game(r,[[f+1 for f,c in enumerate(counts) for _ in range(int(c))] for counts in hand])
                    while g.rewards is None:
                        obs=g.observe()
                        v=float(u[len(g.history),i])
                        if strategy=='random':
                            a=obs[-1][int(v*len(obs[-1]))]
                        elif strategy=='prob':
                            a=heuristic(obs,r)
                        else:
                            a=13 if not g.history else 0 if v<.55/1.55 or g.history[-1]==60 else g.history[-1]+1
                        g.step(a)
                    self.assertEqual(int(lengths[i]),len(g.history)+1)
                    self.assertEqual(int(wins[i]),g.rewards[i%2])

    def test_learner_target(self):
        n=128
        torch.manual_seed(9)
        seats=torch.arange(n)%2
        result,turns,data=rollout(Policy(),None,deal(n),seats,collect=True)
        target=data[-1]
        expected=torch.cat([result[turns>i]*torch.where(seats[turns>i]==i%2,1,-1) for i in range(int(turns.max()))])
        torch.testing.assert_close(target,expected)
        self.assertEqual(int(target.shape[0]),int(turns.sum()))
    def test_multiplayer(self):
        g=Game(Rules(3),[[2]*5,[6]*5,[4]*5])
        g.step(14);g.step(15);g.step(16)
        self.assertEqual(g.step(0),[-1,0,1])
    def test_paired(self):
        a=paired('random','trust',128,10)
        b=paired('random','trust',128,10)
        np.testing.assert_array_equal(a,b)
    def test_resume_exact(self):
        with tempfile.TemporaryDirectory() as d:
            def train(k,n,resume=False):
                folder=pathlib.Path(d)/k
                cmd=[sys.executable,'-m','dicelab.train','--steps',str(n),'--every','3','--batch','48','--eval_pairs','32','--out',str(folder)]
                subprocess.run(cmd+(['--resume'] if resume else []),check=True,capture_output=True)
                return torch.load(folder/'final.pt',weights_only=True)['model']
            a=train('only',9)
            train('split',3)
            b=train('split',9,True)
            for k in a:torch.testing.assert_close(a[k],b[k],rtol=0,atol=0)
