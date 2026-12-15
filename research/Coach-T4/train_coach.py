"""Train DiceLab's cross-opponent PPO coach on one Mac or T4. Requires the bundled dicelab package."""
from pathlib import Path
import sys,hashlib,random,copy,os,json,argparse,time,platform
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import torch,numpy as np
from dicelab import arena,train,policy

HERE=Path(__file__).resolve().parent
# We sample the opponent once per update. No opponent IDs are given to the policy.
# Probabilities of a fixed opponent plus stochastic bluffing, frozen PPO and self-play.
POOL=['prob']*5+['patient']*5+['skeptic']*5+['full-17']*4+['full-29']*4+['only19']*3+['daring']*2+['self']*4+['past']*3+['loose']*2
_orig_rule=arena.rule
arena.THRESHOLD.update({'patient':.15,'loose':.05,'daring':.15})
def expanded_rule(name,x,need,legal):
    if name=='only19':
        action=torch.where(legal[:,19],19,0)
        return torch.zeros_like(legal,dtype=torch.float32).scatter_(1,action[:,None],1.)
    if name=='daring':
        p=_orig_rule('daring',x,need,legal)
        force=(x[:,70:].sum(1)<2)&legal[:,19]
        return torch.where(force[:,None],torch.zeros_like(p).index_fill_(1,torch.tensor([19],device=x.device),1.),p)
    return _orig_rule(name,x,need,legal)
arena.rule=expanded_rule

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def fit(a):
    out=a.out.resolve()
    out.mkdir(exist_ok=True,parents=True)
    dev=a.device
    if dev=='cuda' and not torch.cuda.is_available():
        raise RuntimeError('No GPU on this runtime. Select a T4 GPU before running.')
    torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    schedule=random.Random(a.seed)
    old={k:policy.load_policy(ROOT/'results'/k/'final.pt',dev) for k in ('full-17','full-29')}
    model=policy.Policy(history='full',mode='cancel',hidden=128,min_bid=3).to(dev)
    opt=torch.optim.Adam(model.parameters(),lr=a.lr,eps=1e-5)
    source=[Path(__file__),*(Path(m.__file__) for m in (arena,train,policy)),*(ROOT/'results'/k/'final.pt' for k in old)]
    hashes={str(path.resolve().relative_to(ROOT)):sha(path) for path in source}
    options={k:v for k,v in vars(a).items() if k not in ['out','resume','device','threads','until']}
    device_name=torch.cuda.get_device_name() if dev=='cuda' else platform.processor()
    info=dict(device=dev,hw=device_name,python=platform.python_version(),torch=str(torch.__version__),numpy=np.__version__,
              cuda=torch.version.cuda,started=time.strftime('%Y-%m-%d %H:%M:%S %z'),device_threads=a.threads)
    cfg=dict(options=options,weights=POOL,sources=hashes,launches=[])
    print(info,flush=True)
    step=0; elapsed=0.; past=[]
    checkpoint=out/'resume.pt'; trace=out/'trace.jsonl'; conf=out/'config.json'
    if a.resume:
        cfg=json.loads(conf.read_text())
        if cfg['options']!=options or hashes!=cfg['sources']:
            raise ValueError('Changed run settings or input files')
        ck=torch.load(checkpoint,map_location='cpu',weights_only=True)
        model.load_state_dict(ck['model'])
        opt.load_state_dict(ck['optimizer'])
        step=ck['step']; elapsed=ck['seconds']; schedule.setstate(ck['schedule'])
        torch.set_rng_state(ck['rng'])
        if dev=='cuda' and ck['gpu_rng'] is not None:
            torch.cuda.set_rng_state(ck['gpu_rng'])
        for sd in ck['past']:
            m=copy.deepcopy(model).eval()
            m.load_state_dict(sd)
            past.append(m)
        rows=[line for line in trace.read_text().splitlines() if json.loads(line)['step']<=step]
        if len(rows)!=step:raise RuntimeError('Unexpected trace length')
        trace.write_text(''.join(line+'\n' for line in rows))
    elif conf.exists() or trace.exists():
        raise FileExistsError('Choose a new output directory or use --resume')
    info['after_step']=step; cfg['launches'].append(info)
    conf.write_text(json.dumps(cfg,indent=2)+'\n')
    end=a.until or a.steps
    if not step <= end <= a.steps:raise ValueError('Invalid stopping step')
    start=time.perf_counter()-elapsed
    with trace.open('a') as f:
        for i in range(step+1,end+1):
            t=time.perf_counter()
            r=i/a.steps
            for g in opt.param_groups:g['lr']=a.lr*(1-.84*r*r)
            a.entropy=.033*(1-r)+.003
            which=schedule.choice(POOL)
            rival=(None if which=='self' else (schedule.choice(past) if past else None) if which=='past' else old.get(which,which))
            hands=arena.deal(a.batch,dev)
            seats=torch.randint(2,(a.batch,),device=dev)
            returns,lens,data=arena.rollout(model,rival,hands,seats,collect=True)
            pi,vf,entropy,clip=train.update(model,opt,data,a)
            if not np.isfinite([pi,vf,entropy,clip]).all():raise ArithmeticError('Non-finite metric')
            row=dict(step=i,episodes=i*a.batch,rival='self' if rival is None else which,
                     pi=pi,vf=vf,entropy=entropy,clip=clip,games_s=a.batch/(time.perf_counter()-t),
                     mean_return=returns.mean().item(),length=lens.float().mean().item(),decisions=len(data[0]))
            if i%a.every==0 or i==a.steps:
                if i%a.every==0:
                    past=(past+[copy.deepcopy(model).eval()])[-6:]
                val={k:float((arena.paired(model,old.get(k,k),a.val_pairs,89451,device=dev)[0]>0).mean())
                     for k in ['patient','prob','skeptic','full-17','full-29','only19']}
                row['validation']=val
                row['gpu_peak_MiB']=torch.cuda.max_memory_allocated()/2**20 if dev=='cuda' else None
                print(i,'hands',i*a.batch,'seconds',round(time.perf_counter()-start,1),'dev',*[round(v,3) for v in val.values()],flush=True)
            row['elapsed']=time.perf_counter()-start
            print(json.dumps(row,allow_nan=False),file=f,flush=True)
            if i%a.every==0 or i==end:
                train.save(checkpoint,dict(**train.state(model),optimizer=opt.state_dict(),
                           step=i,seconds=row['elapsed'],rng=torch.get_rng_state(),
                           schedule=schedule.getstate(),gpu_rng=torch.cuda.get_rng_state() if dev=='cuda' else None,
                           past=[m.state_dict() for m in past]))
    if end==a.steps:
        train.save(out/'final.pt',train.state(model))
        print('DONE',sha(out/'final.pt'),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--device',choices=['cpu','cuda'],default='cpu')
    ap.add_argument('--out',type=Path,required=True)
    for k,n in dict(seed=1657,steps=3600,batch=2048,minibatch=2048,threads=1,epochs=3,every=300,val_pairs=768,until=0).items():
        ap.add_argument('--'+k,type=int,default=n)
    ap.add_argument('--lr',type=float,default=.0015)
    ap.add_argument('--resume',action='store_true')
    fit(ap.parse_args())

