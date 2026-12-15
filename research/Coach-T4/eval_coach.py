"""Matched, seat-swapped evaluation, with paired intervals over dice deals."""
from train_coach import ROOT,HERE,sha,arena,policy
from dicelab.bluff import normalized_probs,HANDS,PRIOR
import json,torch,numpy as np

SEED=8876213
N=5000
FAMILIAR=('patient','prob','skeptic','full-17','full-29')
OTHER=('full-43','two-29','last-17','last-29')
TARGET=('only19',)
ACTORS=('full-17','full-29','two-43','local','gpu')
GROUPS=dict(familiar=FAMILIAR,other=OTHER,stress=TARGET,pooled=FAMILIAR+OTHER)
def interval(x,clip=False):
    x=x.mean(axis=1)
    m=float(x.mean())
    delta=1.96*float(x.std(ddof=1))/np.sqrt(len(x))
    low,high=m-delta,m+delta
    if clip: low,high=max(0.,low),min(1.,high)
    return dict(mean=m,lo=float(low),hi=float(high))
def evaluate():
    torch.set_num_threads(1)
    md=dict(seed=SEED,pairs=N,actors=ACTORS,groups=GROUPS,torch=str(torch.__version__),numpy=np.__version__,
            sources={str(p.relative_to(ROOT)):sha(p) for p in [HERE/'eval_coach.py',HERE/'train_coach.py',ROOT/'dicelab'/'arena.py',ROOT/'dicelab'/'policy.py',ROOT/'dicelab'/'bluff.py']})
    paths={k:(HERE if k in ['gpu','local'] else ROOT/'results')/k/'final.pt' for k in ACTORS+OTHER}
    d={}; scores={}; grouped={}
    for a in ACTORS:
        model=policy.load_policy(paths[a])
        probs=normalized_probs(model,HANDS,[(19,)]*len(HANDS),np.ones(len(HANDS)))
        assert np.allclose(probs[:,1:20],0)
        dist={str(i):float((PRIOR[HANDS[:,0]==i]@probs[HANDS[:,0]==i,0])/PRIOR[HANDS[:,0]==i].sum()) for i in range(6)}
        scores[a]=dict(sha=sha(paths[a]),challenge19=float(PRIOR@probs[:,0]),by_ones=dist,vs={},groups={})
        for b in FAMILIAR+OTHER+TARGET:
            opp=policy.load_policy(paths[b]) if b in paths else b
            outcomes,length=arena.paired(model,opp,N,SEED)
            assert (np.abs(outcomes)==1).all()
            y=d[a+'__'+b]=(outcomes>0).astype('u1')
            scores[a]['vs'][b]=dict(**interval(y,True),wins=int(y.sum()),seat0=float(y[:,0].mean()),seat1=float(y[:,1].mean()),length=float(length.mean()))
        for name,group in GROUPS.items():
            z=grouped[a,name]=np.mean([d[a+'__'+b] for b in group],axis=0)
            scores[a]['groups'][name]=dict(**interval(z,True),vs_full17=interval(z-grouped['full-17',name]))
        print(a,*[f'{name} {v["mean"]:.3%}' for name,v in scores[a]['groups'].items()],flush=True)
    np.savez_compressed(HERE/'paired.npz',**d)
    md['model_hashes']={k:sha(p) for k,p in paths.items()}
    md['results']=scores
    md['npz_sha']=sha(HERE/'paired.npz')
    (HERE/'evaluation.json').write_text(json.dumps(md,indent=2)+'\n')
if __name__=='__main__':evaluate()
