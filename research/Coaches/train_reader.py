"""Compute restricted best replies, then train two gates on public action histories.
No opponent hand, ID, match result or next action is supplied to a deployed policy.
Run python3 -B research/Coaches/train_reader.py from DiceLab/.
"""
import sys, json,base64,hashlib,time,math,os
from pathlib import Path
import numpy as np
import torch
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
from dicelab.bluff import HANDS,PRIOR,FACE,QUANTITY,SUPPORT,wild_on
from dicelab.policy import load_policy
from dicelab.response import reveal,probs,HIT,CREDIT
KEYS=['full-17','full-29','trust','probability','skeptic','fours']
CUT={'trust':.15,'probability':.5,'skeptic':.69}
def dump(data,file):
    Path(file).write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n')

def chance(w):
    need=QUANTITY[None,:]-SUPPORT[w][:,FACE]
    def row(p):
        return [sum(math.comb(5,i)*p**i*(1-p)**(5-i) for i in range(k,6)) for k in range(7)]
    t=np.array([row(1/6),row(1/3)])
    a=t[(w*(FACE!=0))[None,:],np.clip(need,0,6)]
    a[need<=0]=1
    return a
CHANCE=np.stack([chance(0),chance(1)])
def heuristic(key,w,last):
    """Matches the browser practice policy, including ascending tie-breaking."""
    if key=='fours':
        return np.full(252,19 if last<19 else 0,dtype=np.int16)
    if last==60:return np.zeros(252,dtype=np.int16)
    p=CHANCE[w]
    low=max(12,last)
    a=low+1+np.argmax(p[:,low:],axis=1)
    if last:a[p[:,last-1]<CUT[key]]=0
    return a

def solve(key):
    # First action, or reaction to one opener. If challenged, reveal. If
    # raised again, challenge. Sum over 252 hidden hands, weighted by multiplicity.
    model=load_policy(ROOT/'results'/key/'final.pt') if key not in CUT and key!='fours' else None
    memo={}
    def get(h):
        if model is not None:return probs(model,h)
        idx=(int(wild_on(h)),h[-1] if h else 0)
        if idx not in memo:memo[idx]=np.eye(61)[heuristic(key,*idx)]
        return memo[idx]
    def value(h,reach):
        w=int(wild_on(h))
        joint=get(h)*reach[:,None]
        end=reveal(joint[:,0],w,h[-1])
        true=np.einsum('ajk,ka->aj',HIT[w],joint[:,1:],optimize=False)
        return end+joint[:,1:].sum()-np.take_along_axis(true,CREDIT[w],axis=1).sum(0)
    Q=np.zeros((49,252,61),np.float64)
    base=get(())*PRIOR[:,None]
    emission=np.zeros((49,61))
    emission[0]=base.sum(0)
    for a in range(13,61):
        r=base[:,a]
        emission[a-12]=np.einsum('i,ij->j',PRIOR,get((a,)))
        Q[0,:,a]=value((a,),PRIOR)
        if r.sum()<1e-16:continue
        Q[a-12,:,0]=r.sum()-reveal(r,int(wild_on((a,))),a)
        for b in range(a+1,61):Q[a-12,:,b]=value((a,b),r)
    return Q,emission
def train():
    torch.set_num_threads(1)
    q=[];em=[]
    for key in KEYS:
        t=time.monotonic()
        v,e=solve(key)
        q.append(v);em.append(e)
        print(key,'best restricted WR',round(np.einsum('ij,j->i',v.max(2),PRIOR).sum()/2,5),'time',round(time.monotonic()-t,2),flush=True)
    q=np.stack(q);em=np.stack(em)
    assert np.allclose(em.sum(-1),1)
    # A small common prior avoids undefined replies for out-of-distribution bids.
    weights=np.vstack([np.ones(6)/6, np.eye(6)*.96+.04/6,
                        [.475,.475,.0125,.0125,.0125,.0125],
                        [.01,.01,.32,.32,.32,.02]])
    assert np.allclose(weights.sum(1),1)
    tables=[];wr=[]
    invalid=np.zeros((49,61),bool);invalid[0,:13]=True
    for r in range(1,49):invalid[r,1:r+13]=True
    for mix in weights:
        v=np.einsum('i,ijkl->jkl',mix,q)
        # Round only sub-nanoscopic tie noise; unreachable states open when legal.
        a=np.where(invalid[:,None,:],-1,v.round(13)).argmax(2)
        assert not invalid[np.arange(49)[:,None],a].any()
        gains=np.take_along_axis(q,a[None,:,:,None],axis=3)[...,0]
        wr.append(np.einsum('ijk,k->ij',gains,PRIOR).sum(1)/2)
        tables.append(a)
    tables=np.stack(tables).astype('uint8')
    wr=np.stack(wr)
    assert np.all(np.isfinite(wr)) and wr.min()>=0 and wr.max()<=1
    print('exact performance by expert\n',np.round(wr,4),flush=True)
    # Offline selection training. Simulate the stream of visible first actions,
    # using the precise conditional emission likelihood. No hidden type in the gate.
    # Score each expert before seeing the next action, using exact expected return.
    rng=np.random.default_rng(90201)
    total=96*6
    length=96
    own=rng.random((length,total))
    enemy=rng.random((length,total))
    seats=(np.arange(length)[:,None]+rng.integers(2,size=total))%2
    fixed=np.tile(np.arange(6),96)
    switch=(fixed+rng.integers(1,6,size=total))%6
    opend=np.stack([np.bincount(t[0],PRIOR,minlength=61) for t in tables]).cumsum(1)
    dist=em.cumsum(2)
    trials=[]
    for role in ['read','scout']:
        for alpha in ([.45,.68,.82,.94,1] if role=='read' else [.82,.95,1]):
            for mix in [.025,.10,.24]:
                for temp in [.35,.75,1.2]:
                    score=np.zeros((total,6))
                    value=[]
                    for j in range(length):
                        if j==0 or role=='read' or j<=32:
                            p=np.exp((score-score.max(1,keepdims=True))*temp)
                            p/=p.sum(1,keepdims=True)
                            pi=np.einsum('ij,kj->ik',p,wr).argmax(1)
                        key=fixed if role=='scout' else np.where((j>=48)&(np.arange(total)%3!=0),switch,fixed)
                        value.append(wr[pi,key])
                        if role=='scout' and j>=32:continue
                        context=np.where(seats[j],0,np.minimum(60,(opend[pi]<=own[j,:,None]).sum(1))-12)
                        a=np.minimum(60,(dist[key,context]<=enemy[j,:,None]).sum(1))
                        e=em[:,context,a].T
                        evidence=np.log((1-mix)*e+mix/49)
                        score=alpha*score+(evidence-evidence.max(1,keepdims=True))
                    avg=float(np.mean(value if role=='read' else value[32:]))
                    trials.append(dict(role=role,alpha=alpha,mix=mix,temp=temp,expected=avg))
    best={r:max((t for t in trials if t['role']==r),key=lambda t:t['expected']) for r in ['read','scout']}
    print(best)
    dump(trials,HERE/'gate-fit.json')
    summary=dict(keys=KEYS,weights=weights.tolist(),wr=wr.tolist(),fit=best,booth=32,
                 source={key:hashlib.sha256((ROOT/'results'/key/'final.pt').read_bytes()).hexdigest() for key in KEYS[:2]})
    dump(summary,HERE/'reader.json')
    np.savez_compressed(HERE/'reader.npz',actions=tables,em=em,wr=wr)
    data=dict(summary,actions=base64.b64encode(tables.tobytes()).decode(),
              emissions=base64.b64encode(em.astype('<f8').tobytes()).decode())
    (ROOT/'web/reader-data.js').write_text('window.CoachReaderData='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';\n')
if __name__=='__main__':train()

