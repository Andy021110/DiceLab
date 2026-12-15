"""Reproducible, offline walkthrough. Reuses completed runs and resumes partial ones."""
import json
import sqlite3
import time
from contextlib import closing
import lab
from client import ROOT, encode

PROB="../DiceLab-Challenge/examples/probability.py"
COMMON=dict(b="full-17",games=5000,seed=151215,after=2500,then=PROB)
SCENARIOS=[
    ("learning",lab.config(**COMMON)),
    ("reset",lab.config(reset_a=True,**COMMON)),
    ("fixed",lab.config(a=PROB,**COMMON)),
    ("mirror",lab.config(b="examples/learner.py",games=500,seed=151216))
]


def play(name,cfg):
    file=lab.location(name)
    file.parent.mkdir(exist_ok=True)
    with lab.prepare(cfg) as (actors,manifest):
        new=not file.exists()
        if new:
            file.touch(exist_ok=False)
        with closing(sqlite3.connect(file)) as db:
            if new:
                lab.initialize(db,manifest)
            else:
                lab.require(lab.head(db)[0]==encode(manifest), "同名样例已换版本，请保留旧目录并另建样例")
                lab.verify(db)
            begin=lab.progress(db)["games"]
            t=time.perf_counter()
            lab.advance(db,actors,manifest)
            elapsed=time.perf_counter()-t
            stat=lab.verify(db,True)
            rows=[json.loads(row[0]) for row in db.execute("SELECT body FROM games ORDER BY i")]
            if begin < cfg["games"]:
                print(name, "new games/s",round((cfg["games"]-begin)/elapsed))
            stat["id"]=name
            stat["config"]=cfg
            stat["blocks"]=[]
            for i in range(0,len(rows),100):
                block=rows[i:i+100]
                stat["blocks"].append([sum(row["winner"]==0 for row in block),
                                        sum(row["tags"][0]==0 for row in block)])
            print(name,stat["wins_A"],stat["games"],stat["rate_A"],"replayed",stat["replayed"])
            return stat


if __name__=="__main__":
    stats=[play(k,c) for k,c in SCENARIOS]
    payload=json.dumps(stats,ensure_ascii=False,indent=2)
    (ROOT/"results.json").write_text(payload+"\n",encoding="utf8")
    if (ROOT/"report.html.in").is_file():
        template=(ROOT/"report.html.in").read_text(encoding="utf-8")
        (ROOT/"验收演示.html").write_text(template.replace("/*DATA*/[]",payload),encoding="utf8")
