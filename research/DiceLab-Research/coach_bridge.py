"""Research-only opponent adapter. No changes to the archived adaptive runner."""
import importlib.util
import os
from pathlib import Path
import select
import shutil
import subprocess
import json
from contextlib import closing, contextmanager
from client import ROOT, encode, sha, check_action
from match import prepare as original_prepare

COACHES = {
    'coach-read': '识招 · 每局观察你的第一步，调整下局打法',
    'coach-scout': '研判 · 前 32 局观察，从第 33 局锁定打法，全程计分',
    'coach-guard': '守衡 · 同一手牌可能换着叫',
    'coach-net': '锐锋 · 使用固定神经网络选择动作',
}
WORKER = Path(__file__).with_name('coach_worker.cjs')


def node_binary():
    # GUI-launched MCP clients may omit Homebrew and the macOS Node install path.
    binary = shutil.which('node', path=os.pathsep.join((
        os.environ.get('PATH',''), '/opt/homebrew/bin', '/usr/local/bin')))
    if not binary:
        raise ValueError('这四位教练需要本机 Node.js 18 或更新版。也可先选 ppo 或 probability 陪练。')
    return str(Path(binary).resolve())


class Coach:
    def __init__(self, name):
        if name not in COACHES:
            raise ValueError('未知教练')
        self.proc = subprocess.Popen(
            [node_binary(),str(WORKER),name],cwd='/',env={'LANG':'en_US.UTF-8'},
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        try:
            info = self.receive()
            self.fresh = info.pop('initial')
            self.identity = {**info,'bridge':sha(Path(__file__).read_bytes()),
                             'worker':sha(WORKER.read_bytes()),'coach':name}
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait(timeout=3)
        self.proc.stdin.close()
        self.proc.stdout.close()

    def receive(self):
        out = self.proc.stdout
        if not select.select([out],[],[],10)[0]:
            raise ValueError('本机教练响应超时，请重试同一实验')
        data = out.readline(16384)
        if not data.endswith(b'\n'):
            raise ValueError('教练启动或运行失败，请检查 Node.js 18+ 和完整 web 目录。旧陪练无需 Node。')
        return json.loads(data)

    def call(self,*args):
        self.proc.stdin.write(encode(args)+b'\n')
        self.proc.stdin.flush()
        return self.receive()

    def initial(self):
        return self.fresh

    def begin(self,memory,context):
        return {'tag':self.call('begin',memory)}

    def decide(self,view,memory,state):
        history = [(v['quantity']-1)*6+v['face'] for v in view['history']]
        action = self.call('move',view['my_dice'],history,view['random_unit'])
        return check_action(action,view['legal_actions'])

    def update(self,memory,state,result):
        return self.call('finish',result['player_id'],result['actions'][:-1],result['won'])


@contextmanager
def prepare(cfg):
    if cfg['b'] not in COACHES:
        with original_prepare(cfg) as original:
            yield original
        return
    if cfg['then'] is not None:
        raise ValueError('教练场景不支持中途更换陪练')
    # Let the original runner isolate the submitted Python and fingerprint the engine.
    with original_prepare(dict(cfg,b=None)) as (actors,manifest), closing(Coach(cfg['b'])) as bot:
        manifest['config'] = cfg
        manifest['actors'].append(dict(kind='coach',sha256=sha(encode(bot.identity))))
        manifest['coach'] = bot.identity
        yield actors+[bot],manifest


# lab.verify() also invokes prepare() on full replay. Give it a private module
# namespace so this adapter never patches other callers or bypasses their checks.
_spec = importlib.util.spec_from_file_location('research_lab',ROOT/'lab.py')
lab = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lab)
lab.prepare = prepare
