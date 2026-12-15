"""Transport for DiceLab adaptive v1. Never import a participant into the referee."""
import hashlib
import json
import os
import select
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "DiceLab-Challenge"
sys.path.insert(0, str(BASE))
from players import (PPO_NAMES, RSS_LIMIT, check_action, load_player,
                     peak_bytes, read_entry, EntryError, Fault)


def encode(x):
    # Retain dictionary order: iterating a submission's memory must survive a restart.
    return json.dumps(x, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Participant:
    def __init__(self, spec):
        self.proc = self.ref = None
        self.kind = "static"
        if spec in PPO_NAMES:
            self.ref = load_player(spec)
            self.fingerprint = self.ref.meta["sha256"]
            return
        if sys.platform != "darwin":
            raise EntryError("需要原赛场的 macOS 隔离环境")
        raw = read_entry(ROOT / spec)
        self.fingerprint = sha(raw)
        try:
            self.proc = subprocess.Popen(
                [sys.executable, "-IBS", str(ROOT / "bridge.py")], cwd="/",
                env={"LANG":"en_US.UTF-8"}, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, close_fds=True, bufsize=0)
            os.set_blocking(self.proc.stdin.fileno(), False)
            if self.exchange(None, 3)[0] != "isolated":
                raise EntryError("isolation")
            status, kind = self.exchange(raw.decode("utf8"), 2)
            if status != "ready" or kind not in ("static", "adaptive"):
                raise EntryError("投稿未通过检查 " + str(kind))
            self.kind = kind
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.ref:
            self.ref.close()
        if self.proc:
            p, self.proc = self.proc, None
            if p.poll() is None:
                p.kill()
            p.wait(timeout=2)
            p.stdin.close()
            p.stdout.close()

    def exchange(self, obj, timeout):
        p = self.proc
        deadline = time.monotonic() + timeout
        payload = memoryview(encode(obj) + b"\n" if obj is not None else b"")
        buf = bytearray()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise Fault("timeout")
            rd, wr, _ = select.select([p.stdout], [p.stdin] if payload else [], [],
                                      min(.002, remaining))
            if not rd and not wr and peak_bytes(p.pid) > RSS_LIMIT:
                raise Fault("memory")
            if wr:
                payload = payload[os.write(p.stdin.fileno(), payload):]
            if rd:
                b = os.read(p.stdout.fileno(), 65536)
                if not b:
                    raise Fault("worker_exit")
                buf.extend(b)
                if len(buf) > 264 * 1024:
                    raise Fault("protocol")
                if buf.endswith(b"\n"):
                    break
        if time.monotonic() > deadline:
            raise Fault("timeout")
        status, value, rss = json.loads(buf)
        if rss > RSS_LIMIT or status == "memory":
            raise Fault("memory")
        return status, value

    def call(self, name, *args):
        if self.ref:
            return self.ref.decide(args[0])
        state, result = self.exchange([name, args], .05 if name == "decide" else .1)
        if state != "ok":
            raise Fault(name + "/" + str(result))
        return result

    def initial(self):
        return self.call("initialize") if self.kind == "adaptive" else {}

    def begin(self, memory, context):
        return self.call("begin_game", memory, context) if self.kind == "adaptive" else {}

    def decide(self, view, memory, state):
        if self.kind == "adaptive":
            view = dict(view, memory=memory, game_state=state)
        return check_action(self.call("decide", view), view["legal_actions"])

    def update(self, memory, state, result):
        return self.call("update", memory, state, result) if self.kind == "adaptive" else {}
