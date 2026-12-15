"""Run every T4 snapshot on the same CPU for matched rule tests. Frozen transfer changes only the referee and its visible wild flag."""
import json
from pathlib import Path
import torch,numpy as np
from .arena import THRESHOLD,paired
from .evaluate import bounds
from .policy import load_policy
def main(root=Path('results/gpu'),n=10000,seed=773351):
    torch.set_num_threads(1)
    THRESHOLD['patient']=.15
    source={'always':'always-17','none':'none-17','cancel':'full-17'}
    models={k:load_policy(root/v/'final.pt') for k,v in source.items() if (root/v/'final.pt').is_file()}
    assert models
    data=[]; pairs={}
    for train,m in models.items():
        for mode in source:
            m.config['mode']=mode
            for rival in ['prob','patient','skeptic']:
                win,turns=paired(m,rival,n,seed,mode)
                key=train+'__'+mode+'__'+rival
                pairs[key]=(win>0).astype('uint8')
                pairs[key+'__turns']=turns.astype('uint8')
                row=dict(train=train,mode=mode,rival=rival,win=bounds(pairs[key].mean(1),True),
                         first=float(pairs[key][:,0].mean()),second=float(pairs[key][:,1].mean()),turns=float(turns.mean()))
                if train==mode:print(row,flush=True)
                data.append(row)
    out=dict(n=n,seed=seed,rows=data)
    np.savez_compressed(root/'rule-pairs.npz',**pairs)
    (root/'rule-eval.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
