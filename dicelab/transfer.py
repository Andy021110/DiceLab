"""Exploratory re-test on fresh draws: is the seed-17 'three fives' pattern opponent-specific?"""
from pathlib import Path
import numpy as np, torch, json, argparse
from .bluff import HANDS, PRIOR, probabilities, normalized_probs, EPS
from .arena import THRESHOLD, rule
from .policy import load_policy, features, Policy
from .evaluate import bounds

@torch.no_grad()
def finish(own,rival,hands,opening,u):
    n=len(hands)
    ids=torch.arange(n)
    hist=torch.zeros(n,60)
    hist.scatter_(1,(opening-1)[:,None],1)
    out=torch.zeros(n,dtype=torch.float32)
    opens=torch.zeros(n,dtype=torch.bool)
    for turn in range(1,49):
        seat=turn%2
        a=rival if seat else own
        cards=hands[ids,seat]
        pos=torch.full_like(ids,seat)
        if isinstance(a,Policy):
            p=a(*a.encode(cards,hist,pos))[0].softmax(1)
        else:
            x,d,l=features(cards,hist,pos)
            p=rule(a,x,d,l)
        cdf=p.cumsum(1)
        k=(cdf<=(cdf[:,-1]*u[ids,turn])[:,None]).sum(1)
        called=k==0
        if turn==1:opens=called.clone()
        done=ids[called]
        last=(hist[called]*torch.arange(1,61)).amax(1).long()
        f=(last-1)%6
        c=hands[done].sum(1)
        hit=c.gather(1,f[:,None]).flatten()+c[:,0]*(hist[called,::6].sum(1)==0)*(f!=0)>=(last-1)//6+1
        out[done]=(hit==(seat==1)).float()
        ids=ids[~called]
        if not len(ids):return out,opens
        hist=hist[~called]
        hist.scatter_(1,(k[~called]-1)[:,None],1)
    raise AssertionError('empty game')

def run(out,seed=967201,n=30000):
    torch.set_num_threads(1)
    THRESHOLD['patient']=.15
    rng=np.random.default_rng(seed)
    m=load_policy('results/full-17/final.pt')
    # Sample conditional *own hands* given A opened three fives and has neither a 1 nor a 5.
    likelihood=normalized_probs(m,HANDS,[()]*len(HANDS),np.zeros(len(HANDS)))[:,17]
    weights=PRIOR*likelihood*((HANDS[:,0]+HANDS[:,4])==0)
    p=weights.sum()
    ix=rng.choice(len(HANDS),n,p=weights/p)
    jx=rng.choice(len(HANDS),n,p=PRIOR)
    hands=torch.from_numpy(np.stack([HANDS[ix],HANDS[jx]],axis=1)).float()
    def safest(hand):
        prob=probabilities(hand,PRIOR,True)[12:]
        return int(13+np.argmax(prob>=prob.max()-EPS))
    safer=torch.tensor([safest(h) for h in HANDS])[ix]
    assert not torch.any(safer==17)
    u=torch.tensor(rng.random((n,49),dtype=np.float32))
    meta=dict(n=n,seed=seed,opener='full-17',event_mass=float(p),results=[])
    archive=dict(first_index=ix,second_index=jx,safe=safer.numpy())
    for name in ['full-17','full-29','full-43','patient','prob','skeptic']:
        rival=load_policy('results/'+name+'/final.pt') if '-' in name else name
        w=[]
        for bid in (torch.full_like(safer,17),safer):
            wins=[];opens=[]
            for i in range(0,n,2048):
                sl=slice(i,i+2048)
                win,call=finish(m,rival,hands[sl],bid[sl],u[sl])
                wins.append(win);opens.append(call)
            w.append(torch.stack([torch.cat(wins),torch.cat(opens)],1).numpy().astype(np.int8))
        archive[name]=np.stack(w,axis=1)
        delta=w[0][:,0]-w[1][:,0]
        result=dict(rival=name,original=w[0][:,0].mean(),safe=w[1][:,0].mean(),original_called=w[0][:,1].mean(),
                    safe_called=w[1][:,1].mean(),delta=bounds(delta))
        print(result,flush=True)
        meta['results'].append(result)
    out.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(out/'outcomes.npz',**archive)
    (out/'summary.json').write_text(json.dumps(meta,indent=2))

if __name__=='__main__':run(Path('results/transfer'))
