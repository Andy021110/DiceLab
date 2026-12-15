"""Exact expected win over private deals, both seats and behavioral randomization."""
import json
import numpy as np
from audit import PRIOR,BOTS,SUPPORT,ROLL,QUANTITY,FACES
from response import solve
from robust import TABLE,POLICY

def pay(policy,fixed):
    N=len(PRIOR)
    values=[{},{}]
    # v[m,w,a][i,j] is current player's probability of winning, using
    # policy if m=0 or fixed rule if m=1. Only own index i selects actions.
    for a in [*range(60,12,-1),0]:
        for w in (0,1):
            if not w and not a or w and a%6==1:continue
            if a:
                credit=SUPPORT[w,:,ROLL[a-1]]
                call=(credit[:,None]+credit[None,:]<QUANTITY[a-1]).astype(float)
            for m in [0,1]:
                v=np.zeros((N,N))
                values[m][w,a]=v
                pick=fixed[w,a] if m else policy[w,a]
                for b in (np.unique(pick) if m else np.flatnonzero(pick.sum(0))):
                    rows=np.flatnonzero(pick==b if m else pick[:,b]>0)
                    if not b:
                        assert a
                        q=call[rows]
                    else:
                        assert 13<=b<=60 and b>a
                        nxt=(int(w and b%6!=1),b)
                        q=1-values[1-m][nxt].T[rows]
                    v[rows]+=q if m else pick[rows,b,None]*q
                assert v.min()>=-1e-12 and v.max()<=1+1e-12
    first=np.einsum('i,ij,j->',PRIOR,values[0][1,0],PRIOR)
    second=1-np.einsum('i,ij,j->',PRIOR,values[1][1,0],PRIOR)
    return dict(first=first,second=second,rate=(first+second)/2)

if __name__=='__main__':
    from audit import HERE
    rates={k:pay(TABLE,v) for k,v in BOTS.items()}
    data=dict(id=POLICY['sha256'],rates=rates,one_raise_attack=solve(TABLE))
    print(json.dumps(data,indent=2),flush=True)
    (HERE/'exact.json').write_text(json.dumps(data,indent=2)+'\n')
