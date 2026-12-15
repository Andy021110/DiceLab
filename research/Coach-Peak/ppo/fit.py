"""Weighted best responses to neural policies with second and third raises on selected lines."""
from pathlib import Path
import os
for key in ['OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:
    os.environ[key]='1'
import numpy as np
from itertools import combinations_with_replacement
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
import math, subprocess, base64, json, argparse, time, hashlib

P = Path(__file__).resolve().parent
WEB = P.parents[2]/'web'
hands = list(combinations_with_replacement(range(1,7),5))
counts = np.array([np.bincount(h,minlength=7)[1:] for h in hands])
prior = np.array([120//math.prod(math.factorial(i) for i in c) for c in counts])/7776.
face = (np.arange(61)-1)%6
qty = (np.arange(61)+5)//6
supp = np.stack([counts,counts.copy()])
supp[1,:,1:] += counts[:,:1]
credit = supp[:,:,face].transpose(0,2,1)
need = qty[:,None]-credit
hit = np.array(credit[:,:,None,:]>=qty[:,None,None]-np.arange(6)[:,None],float)
contexts = [()] + [(i,) for i in range(13,61)]
def wild(h):return int(not any(a%6==1 for a in h))
def reveal(distribution,w,a):
    return (hit[w,a]@distribution)[credit[w,a]]
def challenge(distribution,h):
    return distribution.sum()-reveal(distribution,wild(h),h[-1])
def bid(joint,h):
    w=wild(h)
    end=reveal(joint[:,0],w,h[-1])
    truth=np.einsum('ajk,ka->aj',hit[w,1:],joint[:,1:])
    return end+joint[:,1:].sum()-np.take_along_axis(truth,credit[w,1:],1).sum(0)

def model(weights,kind):
    n=0
    W={k:np.frombuffer(base64.b64decode(v),'<f4').astype(float) for k,v in weights.items()}
    layers = [(W[k+'.weight'].reshape(len(W[k+'.bias']),-1).T,W[k+'.bias']) for k in ['body.0','body.2','head']]
    x=np.zeros((252,130))
    x[:,:6]=counts/3
    @lru_cache(maxsize=2400 if kind!='full' else 64)
    def infer(seat,w,h):
        nonlocal n
        n+=1
        a=h[-1] if h else 0
        x[:,6:]=0
        x[:,6]=seat
        x[:,7]=w
        if a:
            x[:,8]=a/60
            x[:,9]=need[w,a]/5
            x[:,9+a]=1
            for b in h:x[:,69+b]=1
        y=x
        for i,(weight,bias) in enumerate(layers):
            y=y@weight
            y+=bias
            if i<2:np.tanh(y,out=y)
        logits=y[:,:61]
        logits[:,1:]+=W['offset'][5+need[w,1:].T]
        logits[:,1:a+1]=-np.inf
        if not a:logits[:,:13]=-np.inf
        logits-=logits.max(1,keepdims=True)
        np.exp(logits,out=logits)
        logits/=logits.sum(1,keepdims=True)
        assert np.isfinite(logits).all() and np.max(abs(logits.sum(1)-1)) < 1e-10
        return logits
    def probs(h):
        return infer(len(h)%2,wild(h),h[{'last':-1,'two':-2,'full':0}[kind]:])
    return probs,lambda:n

def means(q):
    v=q.max(2)@prior
    return [float(v[0]),float(v[1:].sum()),float(v.sum()/2)]

def solve(pack):
    ident,kind,weights,budget=pack
    # Accelerate may leave stale FP flags in matmul. Validate each distribution,
    # the action values, and the aggregate probabilities explicitly.
    np.seterr(divide='ignore',over='ignore',invalid='ignore')
    t=time.monotonic()
    probs,calls=model(weights,kind)
    opening=probs(())*prior[:,None]
    emissions=np.array([prior@probs(h) for h in contexts])
    Q=np.full((49,252,61),-1.0)
    candidates=[]
    for i,h in enumerate(contexts):
        r=opening[:,h[-1]] if h else prior
        if h:Q[i,:,0]=challenge(r,h)
        if r.sum()<1e-12:continue
        # A first raise is followed by either a showdown or a mandatory challenge.
        for a in range(i+13,61):
            path=h+(a,)
            joint=probs(path)*r[:,None]
            Q[i,:,a]=bid(joint,path)
            if a>=36:continue
            for b in range(a+1,37):
                mass=joint[:,b].sum()
                if mass<1e-6:continue
                candidates.append((i,path+(b,),joint[:,b].copy()))
    assert np.all(Q.max(2)>-1e-10)
    base=means(Q)
    old=Q.argmax(2).astype('u1')
    score=Q.max(2)
    # Rank branches by the mass of losses that an additional raise could recover.
    ranked=[]
    for i,h,r in candidates:
        a=h[-2]
        # Include near-best alternative first moves. The margin is weighted by
        # opening probability because Q and r are unnormalised joint weights.
        gap=score[i]-Q[i,:,a]
        at_risk=reveal(r,wild(h),h[-1])
        priority=prior@(at_risk*np.exp(-gap/(r.sum()*.4+1e-20)))
        if priority>1e-7:ranked.append((float(priority),i,h,r))
    baseline_calls=calls()
    ranked.sort(key=lambda x:-x[0])
    extra={}
    for _,i,h,r in ranked[:budget]:
        v=challenge(r,h)
        opts=[v]
        for a in range(h[-1]+1,min(h[-1]+15,42)+1):
            path=h+(a,)
            opts.append(bid(probs(path)*r[:,None],path))
        opt=np.argmax(opts,axis=0)
        Q[i,:,h[-2]]+=np.max(opts,axis=0)-v
        if opt.any():extra[h]=np.where(opt>0,opt+h[-1],0).astype('u1')
    final=means(Q)
    assert min(np.array(final)-base)>-1e-12
    action=Q.argmax(2).astype('u1')
    # Sparse table of reachable second raises. Otherwise challenge.
    changes=[]
    for h,turn in sorted(extra.items()):
        i=0 if len(h)==2 else h[0]-12
        code=sum(v*61**k for k,v in enumerate(h))
        for ix in np.flatnonzero((turn>0)&(action[i]==h[-2])):
            changes.append((code*252+int(ix))*64+int(turn[ix]))
    assert len(changes)==len(set(x//64 for x in changes))
    # Consider a third raise after freezing earlier responses.
    third=[]
    for _,i,h,r in ranked[:budget]:
        if h not in extra:continue
        turn=extra[h]
        for a in sorted(set(turn[(turn>0)&(action[i]==h[-2])].tolist())):
            mask=(turn==a)&(action[i]==h[-2])
            joint=probs(h+(a,))*r[:,None]
            for b in range(a+1,41):
                path=h+(a,b)
                r2=joint[:,b].copy()
                if prior[mask].sum()*r2.sum()<1e-7:continue
                loss=reveal(r2,wild(path),b)
                p=prior[mask]@loss[mask]
                if p>1e-7:third.append((float(p),i,path,r2,mask))
    third.sort(key=lambda x:-x[0])
    late=[]
    added=np.zeros(2)
    for _,i,h,r,mask in third[:budget]:
        v=challenge(r,h)
        opts=[v]
        for a in range(h[-1]+1,min(h[-1]+15,48)+1):
            path=h+(a,)
            opts.append(bid(probs(path)*r[:,None],path))
        opt=np.argmax(opts,axis=0)
        added[int(i!=0)]+=prior[mask]@(np.max(opts,axis=0)-v)[mask]
        code=h[-3]+61*h[-1]+3721*(h[0] if i else 0)
        for ix in np.flatnonzero(mask & (opt>0)):
            late.append((code*252+int(ix))*64+int(opt[ix])+h[-1])
    assert len(late)==len(set(x//64 for x in late))
    deeper=list(np.array(final)+np.r_[added,added.mean()])
    assert np.isfinite(Q).all() and min(final)>=0 and max(final)<=1.0000001
    assert np.max(abs(emissions.sum(1)-1))<1e-10
    details=dict(id=ident,baseline=base,improved=deeper,two=final,thirdActions=len(late),thirdLines=min(budget,len(third)),selectedLines=min(budget,len(ranked)),candidateLines=len(ranked),extraActions=len(changes))
    print(ident,round(time.monotonic()-t,2),'s',baseline_calls,calls(),len(candidates),len(ranked),len(changes),round(100*base[-1],3),'->',round(100*final[-1],3),round(100*deeper[-1],3),len(late),flush=True)
    return details,action,old,emissions.astype('<f4'),np.array(changes,dtype='<u4'),np.array(late,dtype='<u4')

def enc(a):return base64.b64encode(a.tobytes()).decode('ascii')
def run():
    parser=argparse.ArgumentParser()
    parser.add_argument('--jobs',type=int,default=3)
    parser.add_argument('--budget',type=int,default=550)
    parser.add_argument('--ids',nargs='+')
    parser.add_argument('--out',type=Path,default=P)
    args=parser.parse_args()
    source="""global.window=global;require('./data.js');require('./net-coach.js');
const items=LAB.models.map(m=>[m.id,m.history,LAB.weights[m.id]]);
items.push(['coach-net','full',CoachNetWeights]);
process.stdout.write(JSON.stringify(items));"""
    inp=json.loads(subprocess.check_output(['node','-e',source],cwd=WEB))
    out=args.out
    out.mkdir(parents=True,exist_ok=True)
    jobs=[(*item,args.budget) for item in inp if not args.ids or item[0] in args.ids]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        rows=list(pool.map(solve,jobs))
    details,action,old,em,changes,late=zip(*rows)
    table=dict(ids=[d['id'] for d in details],hands=[''.join(map(str,h)) for h in hands],first=enc(np.stack(action)),emissions=enc(np.stack(em)),extra=[enc(a) for a in changes],late=[enc(a) for a in late])
    payload=json.dumps(table,separators=(',',':'))
    (out/'ppo.js').write_text((P/'runtime.js.in').read_text().replace('@@DATA@@',payload))
    subprocess.run(['node',str(P/'matrix.cjs'),str(out.resolve()),'--write'],check=True)
    m=json.loads((out/'matrix.json').read_text())
    table.update(wins=m['wins'],n=m['n'])
    payload=json.dumps(table,separators=(',',':'))
    (out/'ppo.js').write_text((P/'runtime.js.in').read_text().replace('@@DATA@@',payload))
    summary=dict(budget=args.budget,players=details,tableSHA256=hashlib.sha256((out/'ppo.js').read_bytes()).hexdigest(),old=enc(np.stack(old)),sources={f:hashlib.sha256((WEB/f).read_bytes()).hexdigest() for f in ['engine.js','net-coach.js','data.js']})
    (out/'table.json').write_text(json.dumps(summary,indent=2)+'\n')

if __name__=='__main__':run()

