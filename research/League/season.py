"""Offline two-seat season. No participant shares state across seats or opponents."""
from contextlib import ExitStack, closing, nullcontext
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import tempfile

from entries import ROOT, require, name, plain, sha, encode, lab, readonly
import match
import arena
import rivals

SCHEMA='dicelab.league.1'


def dump(path, data):
    raw=json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2)+'\n'
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=path.parent,delete=False) as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)


def read(path):
    return json.loads(plain(path).read_text(encoding='utf-8'))


def fingerprint(d):
    return sha(arena.dumps(d).encode())


def make_plan(folder, entries, games, previous=None, demo=False):
    """Capture every source before sampling the holdouts and publishing the commitment."""
    name(folder.name)
    require(not folder.exists(), '已有同名赛季，请选择新名称或继续未完成的赛季。')
    require(type(games) is int and 100<=games<=200000 and games%2==0,
            '每个对手需要 100 至 200,000 的偶数局。')
    defending=None
    if previous:
        old=folder.parent/name(previous)
        summary=verify(old)
        require(summary['demo']==demo, '演练冠军不能转入实赛。')
        prev=read(old/'schedule.json')
        key=summary['champion']
        i=next(i for i,p in enumerate(prev['entries']) if p['project']==key)
        champion=prev['entries'][i]
        for e,_ in entries:
            if e['project']==key:
                require(e['digest']==champion['digest'],'上季冠军应保留上季版本，改版请使用新项目名。')
        entries=[(champion,plain(old/f'p{i}.py').read_bytes())]+[
            (e,src) for e,src in entries if e['project']!=key]
        defending=dict(season=previous,project=key,commitment=summary['commitment'])
    require(1<=len(entries)<=32, '一季可选 1 至 32 个项目，含自动参赛的上届冠军。')
    require(len({e['project'] for e,s in entries})==len(entries) and
            len({e['digest'] for e,s in entries})==len(entries),'同一项目或完全相同的策略请只选一次。')
    require(not previous or len(entries)>1, '已自动加入上季冠军，还需至少一个新的挑战者。')
    for entry, raw in entries:
        require(entry['digest']==sha(raw),'归档源码与定稿指纹不符。')
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        staging=Path(tmp)/'season'
        staging.mkdir()
        for i,(_,raw) in enumerate(entries):
            (staging/f'p{i}.py').write_bytes(raw)
        # No research call can select this draw. Seed space disjoint from Studio's 60-bit seeds.
        nonce=secrets.token_hex(32)
        bots=rivals.sources(nonce)
        for j,src in enumerate(bots):
            (staging/f'b{j}.py').write_bytes(src)
        plan=dict(schema=SCHEMA,season=folder.name,demo=demo,games=games,
                  entries=[e for e,s in entries],previous=defending,nonce=nonce,
                  hidden=list(map(sha,bots)),runner=sha((ROOT/'season.py').read_bytes()))
        dump(staging/'schedule.json',plan)
        receipt=dict(season=folder.name,commitment=fingerprint(plan),gamesPerOpponent=games,
                     roster=[dict(project=e['project'],digest=e['digest']) for e,s in entries])
        dump(staging/'commitment.json',receipt)
        staging.rename(folder)
    return receipt


def schedule(folder):
    require(folder.is_dir() and not folder.is_symlink(),'找不到赛季目录。')
    plan=read(folder/'schedule.json')
    receipt=read(folder/'commitment.json')
    require(plan['schema']==SCHEMA and plan['season']==folder.name==receipt['season']
            and fingerprint(plan)==receipt['commitment'] and receipt['gamesPerOpponent']==plan['games']
            and receipt['roster']==[dict(project=e['project'],digest=e['digest']) for e in plan['entries']],
            '赛季赛前承诺或名单不匹配。')
    require(type(plan['games']) is int and 100<=plan['games']<=200000 and plan['games']%2==0
            and 1<=len(plan['entries'])<=32, '赛程数据不合法。')
    for i,e in enumerate(plan['entries']):
        name(e['project'])
        require(e['digest']==sha(plain(folder/f'p{i}.py').read_bytes()), '参赛策略副本有变化。')
    for j,src in enumerate(rivals.sources(plan['nonce'])):
        require(src==plain(folder/f'b{j}.py').read_bytes() and sha(src)==plan['hidden'][j],
                '陪练不匹配。')
    return plan


def two(actors, cfg, i, states):
    # Both lanes see the same pair of hands. They learn separately so neither
    # may infer the other hand from the game played with the seats reversed.
    result=[]
    memories=[]
    for lane in (0,1):
        row, memory=match.one(actors[::1 if lane==0 else -1], cfg, i, states[lane])
        if lane:
            row['seat'] ^= 1
            row['winner'] ^= 1
            row['tags'].reverse()
        result.append(row)
        memories.append(memory)
    return result,memories


def validate_pair(cfg, i, rows):
    require(len(rows)==2, '缺少换座对局。')
    hands=arena.deal(cfg['seed'],i)
    for lane,row in enumerate(rows):
        require(row['seat']==(match.opener(cfg['seed'],i)^lane) and row['error'] is None,
                '先后手不平衡或存在异常。')
        arena.audit_hand(hands,row['seat'],row)


def audit(db, cfg, spec, actors=None):
    raw,(count,chain,wins,final)=lab.head(db)
    m=json.loads(raw)
    require(m['spec']==spec and count<=cfg['games'], '对局与赛程不符。')
    actual=sha(raw)
    first=second=cursor=0
    sample=None
    states=[[None,None],[None,None]]
    for i,body in db.execute('SELECT i,body FROM games ORDER BY i'):
        require(i==cursor,'牌局对顺序异常。')
        rows=json.loads(body)
        validate_pair(cfg,i,rows)
        if actors:
            expected,states=two(actors,cfg,i,states)
            require(encode(expected)==body, f'第 {i+1} 对牌的重放动作不同。')
        if i==0:
            sample={k:rows[0][k] for k in ('seat','winner','actions')}
        for row in rows:
            if not row['winner']:
                if row['seat']:second+=1
                else:first+=1
        actual=sha(bytes.fromhex(actual)+body)
        cursor+=1
    require((cursor,actual,first+second)==(count,chain,wins), '逐局记录和统计不一致。')
    if actors:
        require(encode(states)==encode(final),'末局学习记录不符。')
    return dict(hash=chain,games=2*cursor,wins=wins,firstWins=first,secondWins=second,example=sample)


def play_pairs(path,cfg,spec,actors,manifest,stop=None):
    require(not path.is_symlink(), '对局存档位置异常。')
    with closing(sqlite3.connect(str(path))) as db:
        m={'spec':spec,'runtime':manifest}
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='slot'").fetchone():
                db.execute("CREATE TABLE slot(id INTEGER PRIMARY KEY,manifest BLOB,state BLOB,seal TEXT)")
                db.execute("CREATE TABLE games(i INTEGER PRIMARY KEY,body BLOB NOT NULL)")
                raw=encode(m)
                lab.save(db,raw,0,sha(raw),0,[[None,None],[None,None]])
        raw,(n,chain,wins,states)=lab.head(db)
        require(raw==encode(m),'环境或策略已发生变化，请使用原环境继续比赛。')
        audit(db,cfg,spec)
        total=cfg['games']
        if stop is not None:
            total=min(total,stop)
        while n<total:
            with db:
                for i in range(n,min(n+25,total)):
                    pair, states=two(actors,cfg,i,states)
                    validate_pair(cfg,i,pair)
                    body=encode(pair)
                    db.execute("INSERT INTO games VALUES(?,?)",(i,body))
                    chain=sha(bytes.fromhex(chain)+body)
                    wins+=sum(1-row['winner'] for row in pair)
                    n=i+1
                lab.save(db,raw,n,chain,wins,states)
            if n%1000==0:
                print(f'  本组已完成 {2*n:,} / {2*total:,} 局',flush=True)
        return audit(db,cfg,spec)


def series(folder,plan,i,j,mode,stop=None):
    seed=(1<<63) | (int(sha((plan['nonce']+'/duel/'+str(j)).encode())[:16],16)>>1)
    # Relative paths in the archive make the complete bundle relocatable.
    sources=[folder/f'p{i}.py', folder/('p0.py' if j==2 else f'b{j}.py')]
    cfg=match.config(*(os.path.relpath(s,match.ROOT) for s in sources),plan['games']//2,seed)
    spec=dict(commitment=fingerprint(plan),row=i,opponent=j,seed=seed,
              actors=[sha(p.read_bytes()) for p in sources])
    path=folder/f'match-{i}-{j}.sqlite'
    with match.prepare(cfg) if mode!='verify' else nullcontext((None,None)) as (actors,manifest):
        if manifest:
            require([a['sha256'] for a in manifest['actors']]==spec['actors'], '载入的参赛版本不一致。')
        if mode=='play':
            result=play_pairs(path,cfg,spec,actors,manifest,stop)
        else:
            with readonly(path) as db:
                result=audit(db,cfg,spec,actors)
        if j==2:
            opponent='上届冠军 · '+plan['previous']['project']
        else:
            opponent=['盲测 A','盲测 B'][j]
        return dict(opponent=opponent,kind='champion' if j==2 else 'hidden',**result)


def table(folder,mode='verify',stop=None):
    plan=schedule(folder)
    if mode!='verify':
        require(sha((ROOT/'season.py').read_bytes())==plan['runner'],'赛季执行器已变化。')
    games=plan['games']
    previous=plan['previous']
    rows=[]
    for i,e in enumerate(plan['entries']):
        results=[]
        for j in range(3 if i and previous else 2):
            if mode=='play':
                print(f"正在核对或运行 {e['project']} · 第 {j+1} 组，每位对手 {games} 局",flush=True)
            r=series(folder,plan,i,j,mode,stop)
            if r['games']!=games:
                require(stop is not None,'缺少完整对局。')
                return
            results.append(r)
        # Champion encounters are a separate diagnostic, never part of the league score.
        hidden=results[:2]
        rows.append(dict(**e,results=results,games=2*games,wins=sum(t['wins'] for t in hidden)))
    # Tied scores go to the stronger worst match, then a precommitted random draw.
    rows.sort(key=lambda x:(-x['wins'],-min(t['wins'] for t in x['results'][:2]),
                             sha((plan['nonce']+x['digest']).encode())))
    for rank,row in enumerate(rows,1):
        row['rank']=rank
    return dict(schema=SCHEMA,season=folder.name,demo=plan['demo'],gamesPerOpponent=games,
                previous=previous['project'] if previous else None,champion=rows[0]['project'],
                commitment=fingerprint(plan),verified=True,rows=rows)


def verify(folder,replay=False):
    result=table(folder,'replay' if replay else 'verify')
    require(read(folder/'standings.json')==result, '榜单与原始记录不符。')
    return result


def run(folder,stop=None):
    with plain(folder/'commitment.json').open('rb') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (folder/'standings.json').exists():
            return verify(folder)
        summary=table(folder,'play',stop)
        if summary:
            require(summary==table(folder),'独立重算计分不一致。')
            dump(folder/'standings.json',summary)
        return summary

