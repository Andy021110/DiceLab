"""Exploratory input interventions on a frozen policy, separate from the retraining comparison."""
import copy, json, torch
import numpy as np
from pathlib import Path
from .arena import THRESHOLD,paired
from .policy import load_policy
from .bluff import HANDS, PRIOR, normalized_probs, FACE, QUANTITY
from .evaluate import SEEDS,HISTORY,bounds
def run(root=Path('results'),n=10000,test_seed=773373):
    torch.set_num_threads(1)
    THRESHOLD['patient']=.15
    dest=root/'history_probe'
    dest.mkdir(exist_ok=True)
    pairs={};rows=[];openings=[]
    for s in SEEDS:
        base=load_policy(root/f'full-{s}/final.pt')
        for step in (0,*range(100,3001,100)):
            actor=load_policy(root/f'full-{s}/step{step}.pt')
            p=normalized_probs(actor,HANDS,[()]*len(HANDS),np.zeros(len(HANDS)))[:,1:]
            aggregate=np.einsum('i,ij->j',PRIOR,p)
            assert np.isfinite(aggregate).all() and np.isclose(aggregate.sum(),1)
            most=int(aggregate.argmax())
            empty=(HANDS[:,4]+HANDS[:,0])==0
            openings.append(dict(seed=s,step=step,mode_bid=most+1,mode_share=float(aggregate[most]),
                three_fives=float(aggregate[16]),three_fives_empty=float((np.sum(PRIOR[empty]*p[empty,16]))/PRIOR[empty].sum()),
                three_fives_supported=float((np.sum(PRIOR[~empty]*p[~empty,16]))/PRIOR[~empty].sum()),
                any_one=float(aggregate[::6].sum())))
        for b in ['patient','skeptic','prob','self','blind']:
            r=base if b=='self' else b
            score={}
            for v in HISTORY:
                m=copy.deepcopy(base)
                m.config['history']=v
                w,_=paired(m,r,n,test_seed)
                pairs[f'{s}__{b}__{v}']=(w>0).astype('uint8')
                score[v]=pairs[f'{s}__{b}__{v}'].mean(1)
            rows.append(dict(seed=s,opponent=b,scores={v:float(arr.mean()) for v,arr in score.items()},
                full_minus_last=bounds(score['full']-score['last']),full_minus_two=bounds(score['full']-score['two'])))
    summary=dict(pairs=n,test_seed=test_seed,rows=rows,openings=openings)
    (dest/'summary.json').write_text(json.dumps(summary,indent=2))
    np.savez_compressed(dest/'paired.npz',**pairs)
    print(json.dumps(rows,indent=2))
if __name__=='__main__': run()
