"""Trusted launcher and reference actors. The judge never imports a submission."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import select
import stat
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
MAX_BYTES=65536
RSS_LIMIT=128*1024*1024
TIMEOUT=.050
PPO_NAMES=('full-17','full-29','full-43')

class EntryError(ValueError):
    pass

class Fault(Exception):
    """This turn was lost. Never substitute another bot."""
    pass

def read_entry(p):
    p=Path(p)
    if p.suffix!='.py' or p.is_symlink() or not p.is_file() or not stat.S_ISREG(p.stat().st_mode):
        raise EntryError('需要一个普通 .py 文件')
    with p.open('rb') as f: data=f.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES: raise EntryError('超过 64 KiB')
    try: data.decode('utf8')
    except UnicodeError: raise EntryError('文件必须为 UTF-8')
    return data

def sha(data):
    return hashlib.sha256(data).hexdigest()

def check_action(a,legal):
    if type(a) is not int: raise Fault('bad_type')
    if a not in legal: raise Fault('illegal')
    return a

def get_view(g,unit):
    hand,seat,h,wild,legal=g.observe()
    return {'player_count':2,'player_id':seat,'dice_per_player':5,'min_bid':3,
            'rule':'cancel','my_dice':list(hand),'wild_active':wild,
            'history':[{'player':i%2,'quantity':(a-1)//6+1,'face':(a-1)%6+1}
                       for i,a in enumerate(h)],
            'legal_actions':list(legal),'random_unit':unit}

def peak_bytes(pid):
    if not hasattr(peak_bytes,'proc'):
        peak_bytes.proc=ctypes.CDLL('/usr/lib/libproc.dylib').proc_pidinfo
    # Darwin PROC_PIDTASKINFO starts with virtual_size, resident_size.
    data=(ctypes.c_uint64*16)()
    size=peak_bytes.proc(pid,4,0,ctypes.byref(data),ctypes.sizeof(data))
    if size<16: return 0
    return int(data[1])

class Submission:
    def __init__(self,src,name='strategy.py'):
        if sys.platform!='darwin': raise EntryError('只启用已实测的 macOS 隔离执行器')
        if len(src)>MAX_BYTES: raise EntryError('超过 64 KiB')
        self.src=src
        self.meta={'kind':'python','name':name,'sha256':sha(src)}
        self.proc=None
        self.peak=0
        self.restarts=0
        self.start()

    def close(self):
        p,self.proc=self.proc,None
        if p is not None:
            if p.poll() is None: p.kill()
            p.wait(timeout=2)
            p.stdin.close()
            p.stdout.close()

    def start(self):
        self.close()
        try:
            self.proc=subprocess.Popen([sys.executable,'-IBS',str(HERE/'worker.py')],
                    cwd='/',env={'LANG':'en_US.UTF-8'},close_fds=True,bufsize=0,
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            if self.exchange(None,3)[0]!='isolated':
                raise EntryError('无法启用隔离，拒绝执行')
            status,why=self.exchange(self.src.decode('utf-8'),2)
            if status!='ready':
                raise EntryError('投稿未通过检查 · '+str(why or status))
        except Fault as e:
            self.close()
            raise EntryError('隔离进程启动失败 · '+str(e))
        except Exception:
            self.close();raise

    def exchange(self,obj,seconds):
        end=time.monotonic()+seconds
        p=self.proc
        if obj is not None:
            try:
                payload=json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()+b'\n'
                while payload:
                    payload=payload[os.write(p.stdin.fileno(),payload):]
            except BrokenPipeError: raise Fault('crash')
        buf=b''
        while True:
            remain=end-time.monotonic()
            if remain<=0: raise Fault('timeout')
            if not select.select([p.stdout],[],[],min(remain,.002))[0]:
                rss=peak_bytes(p.pid)
                self.peak=max(self.peak,rss)
                if rss>RSS_LIMIT: raise Fault('memory')
                continue
            part=os.read(p.stdout.fileno(),512)
            if not part: raise Fault('crash')
            buf+=part
            if len(buf)>512: raise Fault('protocol')
            if buf.endswith(b'\n'): break
        if time.monotonic()>end: raise Fault('timeout')
        try:
            status,value,rss=json.loads(buf)
            if type(status)!=str or type(rss)!=int: raise ValueError()
        except (ValueError,TypeError): raise Fault('protocol')
        self.peak=max(self.peak,rss)
        if rss>RSS_LIMIT: raise Fault('memory')
        return status,value

    def decide(self,obs):
        if self.proc is None:
            if self.restarts>=3: raise EntryError('连续资源故障，停止本场，成绩作废')
            self.restarts+=1
            self.start()
        try:
            status,val=self.exchange(obs,TIMEOUT)
        except Fault:
            self.close();raise
        if status!='ok':
            if status=='memory': self.close()
            raise Fault(status if status in ('bad_type','runtime','illegal','memory') else 'protocol')
        return check_action(val,obs['legal_actions'])

class Reference:
    peak=0
    def __init__(self,name):
        import numpy as np
        self.np=np
        p=HERE/'models'/(name+'.npz')
        digest=sha(p.read_bytes())
        source=json.loads((HERE/'models/manifest.json').read_text())[name]
        if digest!=source['archive_sha256']: raise EntryError('模型文件指纹不一致')
        with np.load(p,allow_pickle=False) as z:
            self.w={k:z[k].astype('float64') for k in z.files}
        self.meta={'kind':'ppo','name':name,'sha256':digest}
        self.index=np.arange(60)%6
        self.qty=np.arange(60)//6+1
    def close(self): pass
    def probabilities(self,obs):
        np=self.np
        h=[(b['quantity']-1)*6+b['face'] for b in obs['history']]
        c=np.bincount(obs['my_dice'],minlength=7)[1:]
        x=np.zeros(130)
        x[:6]=c/3
        x[6]=obs['player_id']
        x[7]=obs['wild_active']
        if obs['wild_active']: c[1:]+=c[0]
        need=self.qty-c[self.index]
        if h:
            x[8]=h[-1]/60
            x[9]=need[h[-1]-1]/5
            x[9+h[-1]]=1
            x[69+np.array(h)]=1
        for key in ('body.0','body.2','head'):
            x=np.einsum('ij,j->i',self.w[key+'.weight'],x,optimize=False) + self.w[key+'.bias']
            if key!='head': x=np.tanh(x)
        x[1:61]+=self.w['offset'][5+need]
        ids=obs['legal_actions']
        scores=x[ids]
        if not np.isfinite(scores).all(): raise EntryError('nonfinite logits')
        p=np.exp(scores-scores.max())
        probs=np.zeros(61)
        probs[ids]=p/p.sum()
        return probs
    def decide(self,obs):
        p=self.probabilities(obs)
        t=obs['random_unit']
        for a in obs['legal_actions']:
            t-=p[a]
            if t<0: return a
        return obs['legal_actions'][-1]

def load_player(spec):
    if spec in PPO_NAMES: return Reference(spec)
    return Submission(read_entry(spec),Path(spec).name)
