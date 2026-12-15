"""CUDA benchmark and resumable grid entry. Run from a local disk or Drive directory."""
import argparse,os,sys,shutil,subprocess,torch,time,json
from pathlib import Path

def launch(tag,folder):
    h,seed=tag.split('-')
    dest=folder/tag
    done=dest/'final.pt'
    if done.is_file():return
    mode=h if h in ('always','none') else 'cancel'
    if mode!='cancel':h='full'
    args=[sys.executable,'-m','dicelab.train','--device','cuda','--history',h,'--seed',seed,
          '--steps','3000','--every','100','--out',str(dest),'--mode',mode]
    if (dest/'resume.pt').is_file():args.append('--resume')
    elif (dest/'config.json').is_file():
        dest.rename(dest.with_name(tag+'-partial-'+str(time.time_ns())))
    subprocess.run(args,check=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tags',nargs='*',default=['bench'])
    p.add_argument('--root',default='gpu-results')
    a=p.parse_args()
    if not torch.cuda.is_available():raise RuntimeError('GPU runtime required')
    print(torch.cuda.get_device_name(0),torch.__version__,flush=True)
    root=Path(a.root)
    root.mkdir(exist_ok=True,parents=True)
    for t in a.tags:
        if t=='bench':
            subprocess.run([sys.executable,'-m','dicelab.bench','--device','cuda','--root',str(root/'bench')],check=True)
        elif t=='grid':
            for seed in [17,29,43]:
                for h in ['full','last','two']:launch(f'{h}-{seed}',root)
        elif t=='eval':
            subprocess.run([sys.executable,'-m','dicelab.evaluate','--root',str(root)],check=True)
        else:launch(t,root)
