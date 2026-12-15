"""Pre-specified paired test. Intervals condition on checkpoints; keep every pair for reanalysis."""
import itertools, csv, argparse, json
from pathlib import Path
import numpy as np
import torch
from .policy import load_policy
from .arena import paired

FIELDS=['model','opponent','games','win','lo','hi','first','second','turns']
SEEDS=(17,29,43)
HISTORY=('full','two','last')
BOTS=('prob','trust','skeptic','random','blind')

def bounds(v,proportion=False):
    m=float(v.mean())
    e=1.96*v.std(ddof=1)/np.sqrt(len(v))
    return m, float(max(0.,m-e) if proportion else m-e),float(min(1.,m+e) if proportion else m+e)

def evaluate(root,pairs=10000,test_seed=773311,seeds=SEEDS,variants=False,short=False):
    root=Path(root)
    torch.set_num_threads(1)
    dest=root/('eval' if not short else 'eval-pilot')
    dest.mkdir(exist_ok=True,parents=True)
    archive={}
    records=[]
    models={}
    def evaluate_pair(a,b,mode='cancel'):
        scores,turns=paired(models.get(a,a),models.get(b,b),pairs,test_seed,mode)
        key=a+'__'+b
        archive[key]=(scores>0).astype(np.uint8)
        archive[key+'__turns']=turns.astype(np.uint8)
        mean,lo,hi=bounds(archive[key].mean(1),True)
        row=dict(zip(FIELDS,[a,b,pairs*2,mean,lo,hi,*map(float,archive[key].mean(0)),float(turns.mean())]))
        records.append(row)
        return row
    for seed in seeds:
        ids=[f'{v}-{seed}' for v in HISTORY]
        for name in ids:
            models[name]=load_policy(root/name/'final.pt')
            for b in BOTS:
                evaluate_pair(name,b)
        for a,b in itertools.combinations(ids,2): evaluate_pair(a,b)
        print(seed,'done',flush=True)
    for b in ['trust','skeptic','blind','random']:
        evaluate_pair('prob',b)
    if not short:
        main='full-17'
        snaps=[main]
        for t in (100,400,1200):
            name=f'full-17-s{t}'
            models[name]=load_policy(root/main/f'step{t}.pt')
            for b in BOTS:evaluate_pair(name,b)
            for older in snaps:evaluate_pair(older,name)
            snaps.append(name)
    if variants:
        for mode in ('always','none'):
            name=mode+'-17'
            models[name]=load_policy(root/name/'final.pt')
            for b in BOTS:evaluate_pair(name,b,mode)
            # Zero-shot reference applies the target wild rule to observations, keeps weights.
            other=mode+'-transfer'
            models[other]=load_policy(root/'full-17'/'final.pt')
            models[other].config['mode']=mode
            for b in BOTS:evaluate_pair(other,b,mode)
            evaluate_pair(name,other,mode)
    tests={}
    for hist in ['two','last']:
        def score(h,s):
            return sum(archive[f'{h}-{s}__{b}'].mean(axis=1) for b in ['trust','skeptic'])/2
        diffs=np.stack([score('full',s)-score(hist,s) for s in seeds])
        tests['full_vs_'+hist]=dict(per_seed=[dict(seed=s,difference=bounds(v),full=float(score('full',s).mean()),
                                      compared=float(score(hist,s).mean())) for s,v in zip(seeds,diffs)],
                                     mean_difference=bounds(diffs.mean(0)))
    np.savez_compressed(dest/'paired.npz',**archive)
    with (dest/'matches.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS)
        w.writeheader()
        w.writerows(records)
    summary=dict(seeds=list(seeds),test_seed=test_seed,pairs=pairs,comparisons=tests,matches=records)
    (dest/'summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(tests,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',default='results')
    p.add_argument('--seeds',nargs='+',type=int,default=SEEDS)
    p.add_argument('--pairs',type=int,default=10000)
    p.add_argument('--variants',action='store_true')
    p.add_argument('--short',action='store_true')
    a=p.parse_args()
    evaluate(a.root,a.pairs,seeds=a.seeds,variants=a.variants,short=a.short)
