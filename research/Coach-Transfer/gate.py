"""Fit a Bayesian selector using observed first moves and expected matchup returns."""
from fit import *
def dump(fn,obj):
    (D/fn).write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def build():
    with np.load(D/'cache.tmp.npz') as data:
        keys=data['keys'].tolist()
        q=data['q'];em=data['em']
    prior=np.array([2,2,2,2,2,2]+[1]*5+[2,2,2,2]+[1]*7,dtype=float)
    prior/=prior.sum()
    new=.96*np.eye(len(keys))[6:]+.04*prior
    new=np.vstack([new,prior])
    invalid=np.zeros((49,61),bool);invalid[0,:13]=True
    for r in range(1,49):invalid[r,1:r+13]=True
    tables=list(np.load(D.parent/'Coaches/reader.npz')['actions'])
    fallback={9:'coach-guard',10:'coach-net',28:'trust',29:'probability'}
    tables+=[None,None]
    for mix in new:
        values=np.einsum('i,ijkl->jkl',mix,q)
        tab=np.where(invalid[:,None,:],-1,values.round(13)).argmax(2).astype('uint8')
        assert not invalid[np.arange(49)[:,None],tab].any()
        tables.append(tab)
    tables+=[None,None]
    wr=[];op=[];scores=json.loads((D/'examples.json').read_text());od=json.loads((D/'opening.json').read_text())
    for i,t in enumerate(tables):
        if i in fallback:
            wr.append([scores[k][list(fallback).index(i)] for k in keys])
            op.append(od[fallback[i]])
        else:
            gains=np.take_along_axis(q,t[None,:,:,None],axis=3)[...,0]
            wr.append(np.einsum('ijk,k->i',gains,PRIOR)/2)
            op.append(np.bincount(t[0],PRIOR,minlength=61))
    wr=np.array(wr)
    assert np.allclose(em.sum(2),1) and np.allclose(np.sum(op,axis=1),1)
    assert np.allclose(wr[:9,:6],np.load(D.parent/'Coaches/reader.npz')['wr'])
    # Unclassified play assumes a noisy mixture, with a conservative utility prior.
    unk=np.einsum('ijk,i->jk',em,prior)
    uniform=(~invalid).astype(float); uniform/=uniform.sum(1,keepdims=True)
    unk=.86*unk+.14*uniform
    em=np.concatenate((em,[unk]))
    wr=np.column_stack((wr,np.where(np.arange(30)==9,.56,np.minimum(.50,wr.min(1)+.04))))
    prior=np.r_[prior*.85,.15]
    return dict(keys=keys+['other'],wr=wr,em=em.astype('<f4'),op=np.array(op),prior=prior,tables=np.stack(tables[11:28]))
def train(d):
    op=d['op'].cumsum(1);em=d['em'].astype(float);dist=em.cumsum(2)
    wr=d['wr'];prior=d['prior']
    n=len(prior)-1
    grid=[]
    for role in ['read','scout']:
        for alpha in ([.65,.8,.92,.975] if role=='read' else [.90,1.]):
            for mix in [.01,.1]:
                for temp in [.55,1.,1.5]:
                    rng=np.random.default_rng(421189)
                    length=96 if role=='read' else 33
                    # Every type is balanced. A third stays fixed, a third switches,
                    # and a third switches to a public-action mixture.
                    total=n*24
                    idx=np.arange(total)
                    initial=idx%n
                    change=(initial+rng.integers(1,n,size=total))%n
                    phase=(idx//n)%3
                    t=rng.integers(25,60,size=total)
                    seat=rng.integers(0,2,size=total)
                    score=np.zeros((total,n+1))
                    vals=[]
                    for j in range(length):
                        logits=score*temp
                        w=np.exp(logits-logits.max(1,keepdims=True))*prior
                        utility=np.einsum('ij,kj->ik',w,wr)
                        assert np.isfinite(utility).all()
                        pi=utility.argmax(1)
                        switch=(role=='read')&(j>=t)&((phase==1)|((phase==2)&(rng.random(total)<.72)))
                        key=np.where(switch,change,initial)
                        vals.append(wr[pi,key])
                        if role=='scout' and j==32:break
                        context=np.where((seat+j)%2,0,np.minimum(60,(op[pi]<=rng.random((total,1))).sum(1))-12)
                        a=np.minimum(60,(dist[key,context]<=rng.random((total,1))).sum(1))
                        e=np.log((1-mix)*em[:,context,a].T+mix/49)
                        score=alpha*score+e-e.max(1,keepdims=True)
                    value=np.mean(vals) if role=='read' else np.mean(vals[-1])
                    grid.append(dict(role=role,alpha=alpha,mix=mix,temp=temp,value=float(value)))
    best={k:max((g for g in grid if g['role']==k),key=lambda r:r['value']) for k in ['read','scout']}
    print(best,flush=True)
    dump('grid.json',grid)
    return best
if __name__=='__main__':
    d=build()
    fitdata=train(d)
    out=dict(fit=fitdata,prior=d['prior'].tolist(),wr=d['wr'].tolist(),keys=d['keys'])
    dump('selector.json',out)
    for k in ['tables','em']:out[k]=base64.b64encode(d[k].tobytes()).decode()
    (D/'model.tmp').write_text(json.dumps(out,separators=(',',':')))
    if (D/'runtime.js.in').is_file():
        (D/'transfer.js').write_text((D/'runtime.js.in').read_text().replace('@@MODEL@@',(D/'model.tmp').read_text()))
