"""Independent exact one-raise attack against a compressed stochastic strategy.
No hidden hand reaches the policy. The attacking player may raise once; after
a counter-raise it must challenge. Full-history best responses are stronger.
"""
import numpy as np
from audit import HANDS,PRIOR,SUPPORT,ROLL,QUANTITY,raw
CREDIT=SUPPORT[:,:,ROLL].transpose(0,2,1)
SUCCESS=(CREDIT[:,:,None,:]+np.arange(6)[None,None,:,None]>=QUANTITY[None,:,None,None]).astype(float)
def reveal(weights,w,last):
    f=last-1
    return (SUCCESS[w,f]@weights)[CREDIT[w,f]]

def raise_then_call(table,w,bid,weights):
    w1=int(w and bid%6!=1)
    d=table[w1,bid]*weights[:,None]
    now=reveal(d[:,0],w1,bid)
    if bid==60:return now
    # Submatrix of all legal future raises. A proposal on 1 is never wild.
    later=np.einsum('ajk,ka->aj',SUCCESS[w1,bid:],d[:,bid+1:],optimize=False)
    hit=np.take_along_axis(later,CREDIT[w1,bid:],axis=1).sum(0)
    return now+d[:,bid+1:].sum()-hit

def solve(table,return_plan=False):
    first_scores=np.array([raise_then_call(table,1,a,PRIOR) for a in range(13,61)])
    opening=table[1,0]
    per=np.zeros((48,252))
    second_actions=np.zeros_like(per,dtype=int)
    for a in range(13,61):
        weights=opening[:,a]*PRIOR
        if not np.any(weights):continue
        w=int(a%6!=1)
        options=[weights.sum()-reveal(weights,w,a)]
        for b in range(a+1,61):
            options.append(raise_then_call(table,w,b,weights))
        per[a-13]=np.max(options,axis=0)
        ix=np.argmax(options,axis=0)
        second_actions[a-13]=np.where(ix,ix+a,0)
    if return_plan:return first_scores.argmax(0)+13,second_actions
    v_first=first_scores.max(axis=0)@PRIOR
    v_second=per.sum(axis=0)@PRIOR
    return dict(attack_first=v_first,attack_second=v_second,attack=(v_first+v_second)/2)
if __name__=='__main__':
    import sys
    for path in sys.argv[1:] or ['robust']:
        if path=='robust':
            import robust
            data=robust.TABLE
        else:data=raw(path)
        print(path,solve(data),flush=True)
