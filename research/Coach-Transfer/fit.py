"""Exact one-bid payoffs and conditional public emissions for transfer coaches."""
from pathlib import Path
import json,subprocess,base64,sys
import numpy as np,torch
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/'Coaches'),str(D.parents[1])]
import train_reader as r
from dicelab.response import reveal,HIT,CREDIT
from dicelab.bluff import PRIOR,wild_on,HANDS
torch.set_num_threads(1)

def solve(mass,codes):
    arr=np.frombuffer(base64.b64decode(codes),dtype=np.uint8).reshape(-1,252,2)
    keys=[()]+[(a,) for a in range(13,61)]+[(a,b) for a in range(13,61) for b in range(a+1,61)]
    lookup=dict(zip(keys,arr))
    def act(h):
        a,b=lookup[h].T
        d=np.zeros((252,61))
        d[np.arange(252),a]=1-mass
        d[np.arange(252),b]+=mass
        return d
    def branch(h,reach):
        w=int(wild_on(h));d=act(h)*reach[:,None]
        gain=reveal(d[:,0],w,h[-1])
        truth=np.einsum('ajk,ka->aj',HIT[w],d[:,1:])
        return gain+d[:,1:].sum()-np.take_along_axis(truth,CREDIT[w],1).sum(0)
    q=np.zeros((49,252,61));e=np.zeros((49,61))
    base=act(())*PRIOR[:,None]
    e[0]=base.sum(0)
    for a in range(13,61):
        reach=base[:,a]
        q[0,:,a]=branch((a,),PRIOR)
        e[a-12]=np.einsum('i,ij->j',PRIOR,act((a,)))
        if reach.sum()<1e-14:continue
        q[a-12,:,0]=reach.sum()-reveal(reach,int(wild_on((a,))),a)
        for b in range(a+1,61):q[a-12,:,b]=branch((a,b),reach)
    return q,e

def fit():
    styles=json.loads((D/'styles.tmp').read_text()) if (D/'styles.tmp').is_file() else json.loads(subprocess.check_output(['node',D/'styles.cjs']))
    fixed=r.KEYS+['full-43','two-43','two-29','last-17','last-29']
    keys=fixed+list(styles)
    q=[];e=[]
    for k in keys:
        x,y=r.solve(k) if k in fixed else solve(*styles[k])
        print(k,round(np.einsum('ij,j->',x.max(2),PRIOR)/2,4),flush=True)
        q.append(x);e.append(y)
    q=np.stack(q);e=np.stack(e)
    np.savez(D/'cache.tmp.npz',q=q,em=e,keys=keys)
if __name__=='__main__':fit()
