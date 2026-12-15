"""Paired deal benchmark for the actual exported DiceLab coach and development policies."""
import sys,math,statistics,itertools,json,time
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
FACES=np.array(list(itertools.combinations_with_replacement(range(1,7),5)),dtype=int)
HANDS=np.stack([np.bincount(h,minlength=7)[1:] for h in FACES])
PRIOR=np.array([120//math.prod(math.factorial(x) for x in h) for h in HANDS])/7776
SUPPORT=np.stack([HANDS,HANDS.copy()])
SUPPORT[1,:,1:]+=HANDS[:,0,None]
ROLL=np.arange(60)%6
QUANTITY=np.arange(60)//6+1
def raw(path):
    data=np.fromfile(path,dtype=np.float32).reshape(2,61,252,61).astype(np.float64)
    data/=np.maximum(1e-30,data.sum(-1,keepdims=True))
    return data
def heuristic(t):
    res=np.zeros((2,61,252),dtype=int)
    tails=np.array([[sum(math.comb(5,i)*p**i*(1-p)**(5-i) for i in range(k,6)) for k in range(7)] for p in [1/6,1/3]])
    tails[:,0]=1.0 # A known truth is exactly one; preserve legal-order tie breaks.
    for w in (0,1):
        b=(QUANTITY[None,:]-SUPPORT[w][:,ROLL]).clip(0,6)
        occ=tails[(ROLL[None,:]>0).astype(int)*w,b]
        for l in [0,*range(13,60)]:
            start=max(l,12)
            res[w,l]=np.where((l>0)&(occ[:,l-1]<t),0,start+1+occ[:,start:].argmax(-1))
    return res
BOTS={name:heuristic(t) for name,t in [('trust',.15),('normal',.50),('skeptic',.69),('shy',.90),('wild',.04)]}
BOTS['fours']=np.broadcast_to(np.where(np.arange(61)[None,:,None]<19,19,0),(2,61,252))
def prepare(n,seed):
    rng=np.random.default_rng(seed)
    ids=rng.choice(252,(n,2),p=PRIOR)
    return np.repeat(ids,2,axis=0),rng.random((2*n,49))
def simulate(table,rival,deals):
    # Separate random draws per player/turn, consistent across settings, never read hidden cards to decide.
    ids,random=deals
    n=len(ids);seat=np.arange(n)%2
    rows=np.arange(n);last=np.zeros(n,int);wild=np.ones(n,int);winner=np.full(n,-1,dtype=int)
    if isinstance(rival,str) and rival not in BOTS:
        import torch
        torch.set_num_threads(1)
        from dicelab.policy import load_policy
        h=torch.zeros((n,60))
        m=load_policy(ROOT/'results'/rival/'final.pt')
    for k in range(49):
        s=k%2;act=np.empty(len(rows),dtype=int)
        for player in [True,False]:
            mask=(seat[rows]==s)==player
            r=rows[mask]
            if not len(r):continue
            i=ids[r,s]
            if player or not isinstance(rival,str):
                p=(table if player else rival)[wild[r],last[r],i]
            elif rival in BOTS:
                act[mask]=BOTS[rival][wild[r],last[r],i];continue
            else:
                with torch.no_grad():
                    p=m(*m.encode(torch.tensor(HANDS[i]),h[r],torch.full((len(i),),s)))[0].softmax(1).double().numpy()
            cdf=np.cumsum(p,axis=1);assert np.allclose(cdf[:,-1],1,atol=1e-6)
            cdf[:,-1]=1.
            act[mask]=(cdf<=random[r,k,None]).sum(-1)
        call=act==0;r=rows[call]
        assert np.all(last[r]>0)
        assert np.all((act[~call]>=13)&(act[~call]<=60)&(act[~call]>last[rows[~call]]))
        f=(last[r]-1)%6
        enough=(SUPPORT[wild[r],ids[r,0],f]+SUPPORT[wild[r],ids[r,1],f])>=(last[r]+5)//6
        winner[r]=np.where(enough,1-s,s)
        rows=rows[~call]
        if not len(rows):break
        a=act[~call];wild[rows]*=a%6!=1
        last[rows]=a
        if isinstance(rival,str) and rival not in BOTS:h[rows,a-1]=1
    assert np.all(winner>=0)
    return (winner==seat).reshape(-1,2).astype(float)
def describe(results):
    values=results.mean(axis=1)
    avg=float(values.mean())
    margin=1.96*np.std(values,ddof=1)/math.sqrt(len(values))
    return dict(games=int(results.size),wins=int(results.sum()),rate=avg,lo=max(0,avg-margin),hi=min(1,avg+margin),first=results[:,0].mean(),second=results[:,1].mean())
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('files',nargs='*')
    p.add_argument('--pairs',type=int,default=5000)
    p.add_argument('--seed',type=int,default=8234601)
    p.add_argument('--ppo',default='full-17,full-29')
    p.add_argument('--save',type=Path)
    args=p.parse_args()
    all_results=[]
    rivals=list(BOTS)+list(filter(None,args.ppo.split(',')))
    deals=prepare(args.pairs,args.seed)
    print('strategy',*rivals,flush=True)
    for filename in args.files or ['robust']:
        if filename=='robust':
            import robust
            data=robust.TABLE
        else:data=raw(filename)
        metrics={rival:describe(simulate(data,rival,deals)) for rival in rivals}
        print(Path(filename).stem,*['%.2f'%(100*x['rate']) for x in metrics.values()],flush=True)
        all_results.append(dict(name=Path(filename).stem,matches=metrics))
    if args.save:args.save.write_text(json.dumps(dict(pairs=args.pairs,seed=args.seed,results=all_results),indent=2)+'\n')
