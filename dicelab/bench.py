"""Isolated worker per batch size. Include rollout and optimizer wall time, exclude first 5 updates."""
import subprocess, json, argparse, sys, os, platform, statistics, time
from pathlib import Path

def run(folder,device,batch):
    import torch,resource
    from .train import main
    sys.argv=['train','--device',device,'--out',str(folder),'--steps','35','--every','35','--batch',str(batch)]
    main()
    rows=list(map(json.loads,(folder/'trace.jsonl').read_text().splitlines()))[5:]
    elapsed=sum(batch/r['sps'] for r in rows)
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**(2 if sys.platform=='darwin' else 1))
    gpu=torch.cuda.max_memory_allocated()/2**20 if device=='cuda' else None
    info=dict(batch=batch,updates=len(rows),throughput=len(rows)*batch/elapsed,median_sps=statistics.median(r['sps'] for r in rows),
        max_rss_mib=rss,torch_peak_allocated_mib=gpu,hardware=torch.cuda.get_device_name(0) if device=='cuda' else platform.machine())
    (folder/'performance.json').write_text(json.dumps(info,indent=2))
    print(info)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',default='results/bench')
    p.add_argument('--device',default='cpu',choices=('cpu','cuda'))
    p.add_argument('--worker',type=int)
    a=p.parse_args()
    if a.worker:run(Path(a.root),a.device,a.worker)
    else:
        for b in (256,1024,4096):
            dest=Path(a.root)/f'{a.device}-{b}'
            if (dest/'performance.json').is_file():
                print((dest/'performance.json').read_text());continue
            subprocess.run([sys.executable,'-m','dicelab.bench','--root',str(dest),'--device',a.device,'--worker',str(b)],check=True)
