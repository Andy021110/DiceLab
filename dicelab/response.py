"""Post hoc restricted best responses to a frozen symmetric actor. No latent hand peeking.
A responder may raise at most once, and must challenge if the defender raises again.
Solve exactly within that class by summing over every possible deal and defender reply.
"""
from pathlib import Path
import numpy as np, torch, json, argparse
from .bluff import HANDS, PRIOR, SUPPORT, FACE, QUANTITY, normalized_probs, wild_on
from .policy import load_policy

# [wild,action,own contribution,other hand]. A 1 bid never counts 1 twice.
HIT=(SUPPORT[:,:,FACE].transpose(0,2,1)[:,:,None,:]+np.arange(6)[None,None,:,None]
        >= QUANTITY[None,:,None,None]).astype(np.float64)
CREDIT=SUPPORT[:,:,FACE].transpose(0,2,1)
def reveal(distribution,wild,action):
    j=action-1
    return np.einsum('ij,j->i',HIT[wild,j],distribution)[CREDIT[wild,j]]

def probs(m,h):
    return normalized_probs(m,HANDS,[h]*252,np.full(252,len(h)%2))

def forced_continuation(m,h,reach):
    """Value by responder hand for making h[-1] then calling every subsequent raise."""
    wild=int(wild_on(h))
    distro=probs(m,h)*reach[:,None]
    # Defender challenges this bid, or raises to a new bid that must be false for us to win.
    immediate=reveal(distro[:,0],wild,h[-1])
    future=np.einsum('ajk,ka->aj',HIT[wild],distro[:,1:],optimize=False)
    probs_true=np.take_along_axis(future,CREDIT[wild],axis=1).sum(0)
    return immediate+distro[:,1:].sum()-probs_true

def solve(m):
    first=np.stack([forced_continuation(m,(a,),PRIOR) for a in range(13,61)])
    opening=probs(m,())
    second=np.zeros((48,252))
    response=np.zeros((48,252),dtype=int)
    for i,a in enumerate(range(13,61)):
        reach=opening[:,a]*PRIOR
        options=[reach.sum()-reveal(reach,int(wild_on((a,))),a)]
        for b in range(a+1,61):
            options.append(forced_continuation(m,(a,b),reach))
        response[i]=np.argmax(options,axis=0)
        response[i]=np.where(response[i]==0,0,response[i]+a)
        second[i]=np.max(options,axis=0)
    win0=float(first.max(0)@PRIOR)
    win1=float(second.sum(0)@PRIOR)
    return dict(responder_first=win0,responder_second=win1,
                mean_win=(win0+win1)/2,exploitability_lower_bound=win0+win1-1),dict(
                    first_actions=first.argmax(0)+13,first_scores=first,
                    second_actions=response,second_scores_weighted=second,hands=HANDS,prior=PRIOR)

def validate(m,policy,seed=2810,n=20000):
    """Independent MC replay for both seats using direct face matches and sampled observer views."""
    rng=np.random.default_rng(seed)
    result=[]
    for seat in [0,1]:
        i,j=rng.choice(252,(2,n),p=PRIOR)
        samples=np.empty(n,dtype=np.float64)
        def take(observation):
            p=normalized_probs(m,HANDS[j],observation,np.full(n,1-seat))
            return (p.cumsum(1)<=rng.random((n,1))).sum(1)
        if seat==0:
            h=[(int(a),) for a in policy['first_actions'][i]]
        else:
            a=take([()]*n)
            b=policy['second_actions'][a-13,i]
            h=[(int(x),int(y)) if y else (int(x),) for x,y in zip(a,b)]
        # Skip hands where the responding second seat has already called.
        live=np.array([len(x)==seat+1 for x in h])
        action=np.zeros(n,dtype=int)
        p=normalized_probs(m,HANDS[j[live]],[x for x,t in zip(h,live) if t],np.full(live.sum(),1-seat))
        action[live]=(p.cumsum(1)<=rng.random((live.sum(),1))).sum(1)
        for z,(hist,next_a) in enumerate(zip(h,action)):
            if next_a:hist=hist+(int(next_a),)
            q,f=divmod(hist[-1]-1,6)
            combined=HANDS[i[z]]+HANDS[j[z]]
            hit=combined[f]+(combined[0] if f and all(k%6!=1 for k in hist) else 0)>q
            samples[z]=hit==((len(hist)-1)%2==seat)
        result.append(float(samples.mean()))
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument('models',nargs='+')
    args=p.parse_args()
    torch.set_num_threads(1)
    root=Path('results/response')
    root.mkdir(exist_ok=True)
    for name in args.models:
        m=load_policy(Path('results')/name/'final.pt')
        assert m.config['mode']=='cancel' and m.config['min_bid']==3
        v,t=solve(m)
        v['mc_win']=validate(m,t)
        print(name,v,flush=True)
        assert max(abs(v['mc_win'][k]-v[a]) for k,a in enumerate(['responder_first','responder_second']))<.02
        np.savez_compressed(root/(name+'.npz'),**t)
        (root/(name+'.json')).write_text(json.dumps(v,indent=2))
if __name__=='__main__':main()
