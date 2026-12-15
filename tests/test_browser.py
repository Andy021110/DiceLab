"""Cross-language policy equivalence on opening positions, late bids and wildcard changes."""
import json, numpy as np, pathlib, shutil, subprocess, torch, unittest
from dicelab.policy import load_policy,infer_numpy

@unittest.skipUnless(shutil.which('node') and pathlib.Path('web/data.js').exists(),'Node and browser export required')
class TestBrowser(unittest.TestCase):
    def test_inference(self):
        torch.set_num_threads(1)
        rng=np.random.default_rng(17783)
        items=[]
        for k in range(48):
            hand=rng.integers(1,7,5).tolist()
            history=sorted(rng.choice(np.arange(13,61),k%13,replace=False).tolist())
            items.append((hand,history,len(history)%2))
        data=json.loads(subprocess.run(['node','-e',"""
        global.window=global;
        require('./web/data.js');require('./web/engine.js');
        const cases=JSON.parse(require('fs').readFileSync(0,'utf8'));
        console.log(JSON.stringify(LAB.models.map(m=>[m.id,cases.map(args=>Dice.infer(m.id,...args))])));
        """],input=json.dumps(items),text=True,capture_output=True,check=True).stdout)
        for mid,result in data:
            name,_,step=mid.partition('-s')
            model=load_policy('results/'+name+'/'+('step'+step if step else 'final')+'.pt')
            ps,val=infer_numpy(model,np.stack([np.bincount(h,minlength=7)[1:] for h,_,_ in items]),
                              [b for _,b,_ in items],[s for _,_,s in items])
            np.testing.assert_allclose(ps,[o['probs'] for o in result],atol=5e-6)
            np.testing.assert_allclose(val,[o['value'] for o in result],atol=5e-6)
