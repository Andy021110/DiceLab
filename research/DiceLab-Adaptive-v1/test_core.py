"""Acceptance checks. Only short local series, no provider or model API."""
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import lab
from client import Participant, EntryError, Fault, ROOT, encode
from match import config, prepare, opener

STATIC = "../DiceLab-Challenge/examples/probability.py"
AGENT = "examples/learner.py"

PROBE = """
def initialize():
    return {"n": 0, "ticks": []}

def begin_game(memory, context):
    if sorted(context) != ["player_id", "random_unit"]:
        return 0
    n = memory["n"]
    memory["n"] = 710
    return {"tag": n}

def decide(o):
    if sorted(o) != ["dice_per_player", "game_state", "history", "legal_actions", "memory", "min_bid", "my_dice", "player_count", "player_id", "random_unit", "rule", "wild_active"]:
        return 700
    if o["game_state"]["tag"] != o["memory"]["n"]:
        return 701
    o["memory"]["n"] = 702
    o["game_state"]["tag"] = 703
    return o["legal_actions"][0]

def update(memory, state, result):
    if sorted(result) != ["actions", "my_dice", "player_id", "won"] or result["actions"][-1] != 0:
        return 0
    if state["tag"] != memory["n"]:
        return 1
    memory["ticks"].append(int(result["won"]))
    memory["n"] += 1
    return memory
"""


class Core(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.probe = self.source("probe.py", PROBE)

    def source(self, name, src):
        p = self.path/name
        p.write_text(src,encoding="utf-8")
        return str(p.relative_to(ROOT))

    def run_series(self,cfg):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        with prepare(cfg) as (actors, manifest):
            lab.initialize(db,manifest)
            lab.advance(db,actors,manifest)
        lab.verify(db)
        return db

    def test_new_hands_balanced_seats(self):
        import arena
        for i in range(0,100,2):
            self.assertNotEqual(opener(99,i),opener(99,i+1))
            self.assertNotEqual(arena.deal(99,i),arena.deal(99,i+1))

    def test_views_mutations_and_separate_memory(self):
        db = self.run_series(config(self.probe,self.probe,12))
        a,b = lab.head(db)[1][-1]
        self.assertEqual([a["n"],b["n"]],[12,12])
        self.assertEqual([x+y for x,y in zip(a["ticks"], b["ticks"])],[1]*12)
        self.assertTrue(lab.verify(db,True)["replayed"])

    def test_reset_and_hidden_switch(self):
        for reset in [True,False]:
            db = self.run_series(config(self.probe,self.probe,15,after=8,then=self.probe,reset_a=reset))
            a,b=lab.head(db)[1][-1]
            self.assertEqual([a["n"],b["n"]],[1 if reset else 15,7])
            tags=[json.loads(x)["tags"] for x, in db.execute("SELECT body FROM games ORDER BY i")]
            self.assertEqual(tags[8],[0 if reset else 8,0])

    def test_legacy(self):
        db=self.run_series(config(STATIC,"full-17",32))
        self.assertEqual(lab.head(db)[1][-1],[{},{}])
        self.assertTrue(lab.verify(db,True)["replayed"])

    def test_archived_astra_and_qwen(self):
        folder=ROOT.parent/"DiceLab-双模型投稿"
        if not (folder/"Astra/strategy.py").exists() or not (folder/"Qwen/strategy.py").exists():
            self.skipTest("prior submissions not present")
        db=self.run_series(config("../DiceLab-双模型投稿/Astra/strategy.py",
                                  "../DiceLab-双模型投稿/Qwen/strategy.py",200))
        self.assertTrue(lab.verify(db,True)["replayed"])
        self.assertEqual(lab.head(db)[1][-1],[{},{}])

    def test_caps_and_bad_hooks(self):
        cases = [
            PROBE.replace('return {"n": 0, "ticks": []}', 'return {"x": "a"*262144}'),
            PROBE.replace('return {"tag": n}', 'return {"txt": "a"*8192}'),
            PROBE.replace('return {"n": 0, "ticks": []}', 'return {2: 0}'),
            PROBE.replace('return {"n": 0, "ticks": []}', 'return {"x": float("nan")}'),
            PROBE.replace('return o["legal_actions"][0]', 'return True'),
            PROBE.replace('return o["legal_actions"][0]', 'return 0'),
            PROBE.replace('return {"tag": n}', 'return {"tag": 300}'),
            PROBE.replace('def update(', 'def wrong_name('),
            'import os\ndef decide(o): return 0\n',
        ]
        for i,case in enumerate(cases):
            with self.subTest(case=i),self.assertRaises((Fault,ValueError,EntryError)):
                self.run_series(config(self.source("bad.py",case),self.probe,3))

    def test_budget_and_pinned_source(self):
        for invalid in (0,1000001,True):
            with self.assertRaises(ValueError):
                config(games=invalid)
        cfg=config(self.probe,self.probe,20)
        with closing(sqlite3.connect(":memory:")) as db,prepare(cfg) as (actors,m):
            lab.initialize(db,m)
            with self.assertRaises(ValueError):
                lab.advance(db,actors,m,21)
            self.assertEqual(lab.progress(db)["games"],0)
            lab.advance(db,actors,m,11)
            self.source("probe.py", PROBE+"\n")
            with prepare(cfg) as (changed,other),self.assertRaises(ValueError):
                lab.advance(db,changed,other)
            self.assertEqual(lab.progress(db)["games"],11)

    def test_corrupted_log_or_state(self):
        db=self.run_series(config(AGENT,STATIC,12))
        db.execute("DELETE FROM games WHERE i=4")
        with self.assertRaises(ValueError):
            lab.verify(db)
        db.execute("UPDATE slot SET state='tamper' WHERE id=1")
        with self.assertRaises(ValueError):
            lab.head(db)

    def test_hard_exit_atomic_resume(self):
        cfg=config(AGENT,"full-17",100,after=50,then=STATIC)
        file=self.path/"crash.sqlite"
        with closing(sqlite3.connect(file)) as db,prepare(cfg) as (actors,m):
            lab.initialize(db,m)
            lab.advance(db,actors,m,38)
        # Exit ONLY the disposable test process after two writes inside an unfinished batch.
        child="""
import os,sys,lab,json,sqlite3
db=sqlite3.connect(sys.argv[1])
cfg=json.loads(lab.head(db)[0])['config']
original=lab.one
def injected(actors,cfg,i,mem):
    if i==40:
        os._exit(91)
    return original(actors,cfg,i,mem)
lab.one=injected
with lab.prepare(cfg) as (actors,m):
    lab.advance(db,actors,m)
"""
        run=subprocess.run([sys.executable,"-B","-c",child,str(file)],cwd=ROOT,timeout=10)
        self.assertEqual(run.returncode,91)
        with closing(sqlite3.connect(file)) as db,prepare(cfg) as (actors,m):
            self.assertEqual(lab.verify(db)["games"],38)
            completed=lab.advance(db,actors,m)
            self.assertEqual(completed,lab.advance(db,actors,m))
            self.assertEqual(lab.verify(db,True)["games"],100)
            fresh=self.run_series(cfg)
            self.assertEqual(lab.head(db),lab.head(fresh))
            self.assertEqual(list(db.execute("SELECT * FROM games ORDER BY i")),
                             list(fresh.execute("SELECT * FROM games ORDER BY i")))

    def test_budget_plan(self):
        plan=json.loads((ROOT/"season.json").read_text())
        self.assertEqual(sum(row["series"]*row["games_per_series"] for row in plan["groups"]),1_000_000)
        self.assertEqual(plan["research_games"],plan["evaluation_games"])


if __name__=="__main__":
    unittest.main(verbosity=2)
