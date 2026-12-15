"""Add the 18 public development opponents without changing archived manifests."""
from contextlib import closing, contextmanager
import importlib.util
import json
from pathlib import Path
import subprocess

import coach_bridge as legacy
import peak_bridge as peak
from client import ROOT, encode, sha

WORKER = Path(__file__).with_name('benchmark_worker.cjs')
BENCHMARKS = json.loads(Path(__file__).with_name('benchmark_profiles.json').read_bytes())
COACHES = {**peak.COACHES, **BENCHMARKS}


class Coach(peak.Coach):
    def __init__(self, name):
        if name not in BENCHMARKS:
            super().__init__(name)
            return
        try:
            node = legacy.node_binary()
        except ValueError as exc:
            raise ValueError('公开开发陪练需要本机 Node.js 18 或更新版。也可先选 probability。') from exc
        self.proc = subprocess.Popen(
            [node, str(WORKER), name], cwd='/', env={'LANG': 'en_US.UTF-8'},
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            info = self.receive()
            self.fresh = info.pop('initial')
            self.identity = {**info, 'coach': name, 'bridge': sha(Path(__file__).read_bytes()),
                             'parent': sha(Path(legacy.__file__).read_bytes()), 'worker': sha(WORKER.read_bytes())}
        except BaseException:
            self.close()
            raise


@contextmanager
def prepare(cfg):
    if cfg['b'] not in BENCHMARKS:
        with peak.prepare(cfg) as original:
            yield original
        return
    if cfg['games'] != 64 or cfg['then'] is not None:
        raise ValueError('每位公开开发陪练固定打 64 局，场内换招由陪练自己完成。')
    with legacy.original_prepare(dict(cfg, b=None)) as (actors, manifest), closing(Coach(cfg['b'])) as bot:
        manifest['config'] = cfg
        manifest['actors'].append(dict(kind='coach', sha256=sha(encode(bot.identity))))
        manifest['coach'] = bot.identity
        yield actors + [bot], manifest


_spec = importlib.util.spec_from_file_location('benchmark_lab', ROOT/'lab.py')
lab = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lab)
lab.prepare = prepare
