"""Add a separate peak worker, keeping existing coach manifests replayable."""
from contextlib import closing, contextmanager
import importlib.util
from pathlib import Path
import subprocess

import coach_bridge as legacy
from client import ROOT, encode, sha

PEAK = 'coach-peak'
COACHES = {**legacy.COACHES, PEAK: '应变 · 大师，观察每局公开叫骰和开骰，持续调整打法'}
WORKER = Path(__file__).with_name('peak_worker.cjs')


class Coach(legacy.Coach):
    def __init__(self, name):
        if name != PEAK:
            super().__init__(name)
            return
        self.proc = subprocess.Popen(
            [legacy.node_binary(), str(WORKER), name], cwd='/', env={'LANG': 'en_US.UTF-8'},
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
    if cfg['b'] != PEAK:
        with legacy.prepare(cfg) as original:
            yield original
        return
    if cfg['then'] is not None:
        raise ValueError('教练场景不支持中途更换陪练')
    with legacy.original_prepare(dict(cfg, b=None)) as (actors, manifest), closing(Coach(PEAK)) as bot:
        manifest['config'] = cfg
        manifest['actors'].append(dict(kind='coach', sha256=sha(encode(bot.identity))))
        manifest['coach'] = bot.identity
        yield actors + [bot], manifest


# Full replay calls prepare from the lab module. Isolate it from archived runners.
_spec = importlib.util.spec_from_file_location('peak_lab', ROOT/'lab.py')
lab = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lab)
lab.prepare = prepare
