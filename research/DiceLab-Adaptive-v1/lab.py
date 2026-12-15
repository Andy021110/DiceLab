"""Local pilot. Store only fully completed transactions, never call a model."""
import argparse
from collections import Counter
import json
import re
import sqlite3
import sys
from contextlib import closing
from client import ROOT, sha, encode, Fault, EntryError
from match import prepare, config, one, audit


def require(test, message):
    if not test:
        raise ValueError(message)


def save(db, manifest, cursor, chain, wins, mem):
    state = encode([cursor, chain, wins, mem])
    db.execute("INSERT OR REPLACE INTO slot VALUES(1,?,?,?)",
               (manifest, state, sha(manifest + state)))


def head(db):
    manifest, state, seal = db.execute("SELECT manifest,state,seal FROM slot WHERE id=1").fetchone()
    require(isinstance(manifest, bytes) and isinstance(state, bytes) and
            sha(manifest + state) == seal, "检查点校验失败")
    return manifest, json.loads(state)


def initialize(db, manifest):
    raw = encode(manifest)
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE slot(id INTEGER PRIMARY KEY,manifest BLOB,state BLOB,seal TEXT)")
        db.execute("CREATE TABLE games(i INTEGER PRIMARY KEY,body BLOB NOT NULL)")
        save(db,raw,0,sha(raw),0,[None,None])


def progress(db):
    raw, (n,chain,wins,_) = head(db)
    total = json.loads(raw)["config"]["games"]
    return dict(status="finished" if n == total else "paused", games=n, limit=total,
                wins_A=wins, rate_A=round(wins/n,6) if n else None, hash=chain)


def advance(db, actors, manifest, until=None, batch=100):
    cfg = manifest["config"]
    total = cfg["games"]
    limit = total if until is None else until
    require(type(limit) is int and 0 <= limit <= total, "超出本场额度")
    require(type(batch) is int and batch > 0, "无效分批大小")
    expected = encode(manifest)
    while True:
        with db:
            db.execute("BEGIN IMMEDIATE")
            raw, (n,chain,wins,mem) = head(db)
            require(raw == expected, "配置、代码、运行环境或权重发生变化，拒绝混跑")
            if n >= limit:
                return progress(db)
            end = min(limit,n+batch)
            for i in range(n,end):
                row, mem = one(actors,cfg,i,mem)
                body = encode(row)
                db.execute("INSERT INTO games VALUES(?,?)",(i,body))
                chain = sha(bytes.fromhex(chain) + body)
                wins += int(row["winner"] == 0)
            save(db,raw,end,chain,wins,mem)


def verify(db, replay=False):
    raw, (n,chain,wins,mem) = head(db)
    manifest = json.loads(raw)
    cfg = config(**manifest["config"])
    require(0 <= n <= cfg["games"],"计数不符")
    def scan(actors):
        cursor, expected_wins, expected_hash = 0,0,sha(raw)
        memories = [None,None]
        tags = Counter()
        for i,body in db.execute("SELECT i,body FROM games ORDER BY i"):
            require(cursor == i, "局号缺失或重复")
            row = json.loads(body)
            audit(cfg,i,row)
            if actors:
                other, memories = one(actors,cfg,i,memories)
                require(encode(other)==body, f"第 {i+1} 局重放不符")
            expected_hash = sha(bytes.fromhex(expected_hash) + body)
            expected_wins += int(row["winner"] == 0)
            tags[str(row["tags"][0])] += 1
            cursor += 1
        require((cursor,expected_wins,expected_hash)==(n,wins,chain),"计分或日志指纹不符")
        if actors:
            require(encode(memories)==encode(mem),"末局记忆重放不符")
        return dict(progress(db),verified=True,replayed=bool(actors),tags_A=dict(tags))
    if replay:
        with prepare(cfg) as (actors, current):
            require(encode(current)==raw,"源文件、运行环境或模型已变化")
            return scan(actors)
    return scan(None)


def location(name):
    require(re.fullmatch("[A-Za-z0-9_-]{1,60}",name),"实验名只用英文、数字、下划线和短横")
    return ROOT / "runs" / (name + ".sqlite")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="cmd",required=True)
    job=commands.add_parser("run")
    job.add_argument("name")
    job.add_argument("--a",default="examples/learner.py")
    job.add_argument("--b",default="full-17")
    job.add_argument("--games",type=int,default=1000)
    job.add_argument("--seed",type=int,default=151215)
    job.add_argument("--after",type=int)
    job.add_argument("--then")
    job.add_argument("--reset-a",action="store_true")
    resume=commands.add_parser("resume")
    resume.add_argument("name")
    for cmd in (job,resume):
        cmd.add_argument("--stop-after",type=int)
    check=commands.add_parser("verify")
    check.add_argument("name")
    check.add_argument("--replay",action="store_true")
    commands.add_parser("plan")
    opt=parser.parse_args()
    if opt.cmd=="plan":
        plan=json.loads((ROOT/"season.json").read_text())
        count=sum(v["series"]*v["games_per_series"] for v in plan["groups"])
        require(count==plan["evaluation_games"], "正式赛配额不符")
        return dict(plan,allocated=count)
    path=location(opt.name)
    if opt.cmd=="run":
        cfg=config(opt.a,opt.b,opt.games,opt.seed,opt.after,opt.then,opt.reset_a)
        if opt.stop_after is not None:
            require(0<=opt.stop_after<=cfg["games"],"超出本场额度")
        with prepare(cfg) as (actors,manifest):
            path.parent.mkdir(exist_ok=True)
            require(not path.exists(),"同名实验已存在，请用 resume 或新名称")
            path.touch(exist_ok=False)
            with closing(sqlite3.connect(str(path))) as db:
                initialize(db,manifest)
                return advance(db,actors,manifest,opt.stop_after)
    require(path.is_file() and not path.is_symlink(),"找不到实验")
    with closing(sqlite3.connect(str(path))) as db:
        if opt.cmd=="verify":
            with db:
                db.execute("BEGIN")
                return verify(db,opt.replay)
        verify(db)
        cfg=config(**json.loads(head(db)[0])["config"])
        with prepare(cfg) as (actors,manifest):
            return advance(db,actors,manifest,opt.stop_after)


if __name__=="__main__":
    try:
        print(json.dumps(main(),ensure_ascii=False,indent=2))
    except (ValueError, EntryError, Fault, OSError, sqlite3.Error, ImportError) as exc:
        print("未完成",exc,file=sys.stderr)
        sys.exit(1)
