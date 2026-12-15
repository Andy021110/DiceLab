"""Supplementary, post-pilot comparator pairs with a genuinely different call threshold."""
from pathlib import Path
import json
import numpy as np
import torch
from .arena import THRESHOLD,paired,tail
from .evaluate import SEEDS,HISTORY,bounds
from .policy import load_policy

def main(root=Path('results'),seeds=SEEDS,n=10000,test_seed=773327):
    torch.set_num_threads(1)
    THRESHOLD['patient']=.15
    tails={k:[tail(1/m,b) for b in range(7)] for m,k in [(3,'wild'),(6,'plain')]}
    for row in tails.values():
        assert all((v<.23)==(v<.5) for v in row)
        assert any((v<.15)!=(v<.5) for v in row)
        assert any((v<.69)!=(v<.5) for v in row)
    dest=root/'distinct'
    dest.mkdir(exist_ok=True)
    records=[]; archive={}; by_model={}; diffs={}
    for s in seeds:
        for h in HISTORY:
            name=f'{h}-{s}'
            model=load_policy(root/name/'final.pt')
            vs=[]
            for b in ['patient','skeptic']:
                score,turns=paired(model,b,n,test_seed)
                key=name+'__'+b
                archive[key]=(score>0).astype('uint8')
                archive[key+'__turns']=turns.astype('uint8')
                v=archive[key].mean(1)
                mean,lo,hi=bounds(v,True)
                records.append(dict(model=name,opponent=b,games=n*2,win=mean,lo=lo,hi=hi,first=float(archive[key][:,0].mean()),
                    second=float(archive[key][:,1].mean()),turns=float(turns.mean())))
                vs.append(v)
            by_model[name]=np.mean(vs,axis=0)
    for h in ['last','two']:
        delta=[by_model[f'full-{s}']-by_model[f'{h}-{s}'] for s in seeds]
        diffs[h]=dict(per_seed=[bounds(d) for d in delta],mean=bounds(np.mean(delta,axis=0)))
    np.savez_compressed(dest/'paired.npz',**archive)
    doc=dict(seeds=list(seeds),pairs=n,test_seed=test_seed,probabilities=tails,models={k:float(v.mean()) for k,v in by_model.items()},
             comparisons=diffs,matches=records)
    (dest/'summary.json').write_text(json.dumps(doc,indent=2))
    print(doc['models'],doc['comparisons'])
if __name__=='__main__':main()
