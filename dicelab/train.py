"""PPO with complete episodic returns and alternating-seat sign correction."""
import argparse, copy, csv, json, os, platform, time, random, hashlib, sys
from pathlib import Path
import torch
import numpy as np
from .policy import Policy, HISTORIES, MODES
from .arena import deal, rollout, paired

def save(path,obj):
    tmp=path.with_suffix('.tmp')
    torch.save(obj,tmp)
    os.replace(tmp,path)

def state(model):
    return {'model':model.state_dict(),'config':model.config}

def update(model,optimizer,data,cfg):
    x,need,legal,actions,oldlog,oldval,returns=data
    adv=returns-oldval
    adv=(adv-adv.mean())/adv.std().clamp_min(1e-6)
    stats=[]
    for _ in range(cfg.epochs):
        for i in torch.randperm(len(x),device=x.device).split(cfg.minibatch):
            logits,v=model(x[i],need[i],legal[i])
            logp=logits.log_softmax(1)
            ratio=(logp.gather(1,actions[i,None]).flatten()-oldlog[i]).exp()
            entropy=-(logp.exp()*logp).sum(1).mean()
            pi=-torch.minimum(ratio*adv[i],ratio.clamp(.8,1.2)*adv[i]).mean()
            vf=(v-returns[i]).square().mean()
            loss=pi+0.5*vf-cfg.entropy*entropy
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),0.5)
            optimizer.step()
            stats.append(torch.stack((pi,vf,entropy,(ratio-1).abs().gt(.2).float().mean())).detach())
    return torch.stack(stats).mean(0).cpu().tolist()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--out',default='results/full-17')
    p.add_argument('--history',choices=HISTORIES,default='full')
    p.add_argument('--mode',choices=MODES,default='cancel')
    p.add_argument('--device',default='cpu',choices=['cpu','cuda'])
    for k,t,d in [('seed',int,17),('steps',int,600),('batch',int,1024),('minibatch',int,1024),
                  ('hidden',int,128),('threads',int,1),('epochs',int,3),('every',int,50),
                  ('min_bid',int,3),('eval_pairs',int,1024),('lr',float,.001),('entropy',float,.015)]:
        p.add_argument('--'+k,type=t,default=d)
    p.add_argument('--resume',action='store_true')
    a=p.parse_args()
    path=Path(a.out)
    path.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    dev=a.device
    if dev=='cuda':
        torch.backends.cuda.matmul.allow_tf32=True
    model=Policy(a.history,a.mode,a.hidden,a.min_bid).to(dev)
    opt=torch.optim.Adam(model.parameters(),lr=a.lr,eps=1e-5)
    schedule=random.Random(a.seed)
    ckpt=path/'resume.pt'
    trace=path/'trace.jsonl'
    pool=[]
    start=0
    elapsed=0.
    hashes={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in map(Path,[__file__,Path(__file__).with_name('policy.py'),Path(__file__).with_name('arena.py')])}
    if a.resume:
        conf=json.loads((path/'config.json').read_text())
        for k,v in conf['args'].items():
            if k not in ('out','resume','device','threads','steps') and getattr(a,k)!=v:
                raise ValueError('resume mismatch '+k)
        if hashes!=conf['sources']:
            raise ValueError('Training source changed. Start a new run.')
        c=torch.load(ckpt,weights_only=True,map_location='cpu')
        model.load_state_dict(c['model'])
        opt.load_state_dict(c['optimizer'])
        start=c['step']
        elapsed=c['seconds']
        schedule.setstate(c['schedule'])
        torch.set_rng_state(c['rng'])
        if dev=='cuda' and c['cuda'] is not None:
            torch.cuda.set_rng_state(c['cuda'])
        for sd in c['pool']:
            m=copy.deepcopy(model).eval()
            m.load_state_dict(sd)
            pool.append(m)
        rows=[r for r in trace.read_text().splitlines() if json.loads(r)['step']<=start]
        trace.write_text(''.join(r+'\n' for r in rows))
        with (path/'resumptions.jsonl').open('a') as f:
            print(json.dumps(dict(at=start,args=vars(a))),file=f)
    else:
        if (path/'config.json').exists():
            raise FileExistsError('existing run; use --resume or new --out')
        hardware=torch.cuda.get_device_name(0) if dev=='cuda' else platform.machine()
        conf=dict(args=vars(a),hardware=hardware,platform=platform.platform(),python=sys.version,
                  torch=str(torch.__version__),numpy=np.__version__,params=sum(t.numel() for t in model.parameters()),
                  sources=hashes,started=time.strftime('%Y-%m-%d %H:%M:%S %z'))
        (path/'config.json').write_text(json.dumps(conf,indent=2))
        save(path/'step0.pt',state(model))
    t0=time.perf_counter()-elapsed
    if a.steps<start:
        raise ValueError('steps already exceeded')
    with trace.open('a') as log:
        for step in range(start+1,a.steps+1):
            tic=time.perf_counter()
            r=schedule.random()
            if r<.20:
                rival,name='prob','prob'
            elif r<.45 and pool:
                rival,name=schedule.choice(pool),'pool'
            else:
                rival,name=None,'self'
            h=deal(a.batch,dev)
            seat=torch.randint(2,(a.batch,),device=dev)
            result,ends,data=rollout(model,rival,h,seat,a.mode,a.min_bid,True)
            pi,vf,en,clip=update(model,opt,data,a)
            if not np.isfinite([pi,vf,en,clip]).all():
                raise ArithmeticError('non-finite training metric')
            sec=time.perf_counter()-tic
            ev=None
            if step==1 or step%a.every==0 or step==a.steps:
                wins,_=paired(model,'prob',a.eval_pairs,99991,a.mode,a.min_bid,dev)
                ev=float((wins>0).mean())
                print(path,step,'vs prob',round(ev,3),'games/s',int(a.batch/sec),'mean length',round(ends.float().mean().item(),2),flush=True)
            row=dict(step=step,episodes=step*a.batch,seconds=time.perf_counter()-t0,sps=a.batch/sec,
                     policy_loss=pi,value_loss=vf,entropy=en,clip_fraction=clip,win_rate=ev,opponent=name,
                     turns=ends.float().mean().item(),decisions=len(data[0]),score=result.mean().item())
            print(json.dumps(row,allow_nan=False),file=log,flush=True)
            if step%a.every==0 or step==a.steps:
                if step%a.every==0:
                    pool=(pool+[copy.deepcopy(model).eval()])[-8:]
                save(path/f'step{step}.pt',state(model))
                save(ckpt,dict(**state(model),optimizer=opt.state_dict(),rng=torch.get_rng_state(),
                    cuda=torch.cuda.get_rng_state() if dev=='cuda' else None,step=step,schedule=schedule.getstate(),
                    seconds=time.perf_counter()-t0,pool=[m.state_dict() for m in pool]))
        save(path/'final.pt',state(model))
    print('wall seconds',time.perf_counter()-t0)

if __name__=='__main__':
    main()
