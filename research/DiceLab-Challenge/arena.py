"""DiceLab Challenge. Run from this folder with python3 -B arena.py --help."""
import argparse, contextlib, datetime, hashlib, json, math, random, statistics, sys, time
from collections import Counter
from pathlib import Path
from players import (EntryError, Fault, HERE, TIMEOUT, RSS_LIMIT, MAX_BYTES,
                     get_view, load_player, check_action, sha, Submission)
from referee import Game, Rules

VERSION='challenge.duel.1'
RULES=Rules()
FAULTS={'bad_type','illegal','runtime','timeout','memory','crash','protocol'}
def dumps(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False)
def digest():
    return {f:sha((HERE/f).read_bytes()) for f in ('arena.py','referee.py','players.py','worker.py')}

def deal(seed,pair):
    # Deal and action streams are keyed separately. Only a per-turn fraction is exposed.
    dice=random.Random(f'dice/{seed}/{pair}')
    return [[dice.randrange(1,7) for _ in range(5)] for _ in range(2)]

def stream(seed,pair,seat):
    return random.Random(f'act/{seed}/{pair}/{seat}')

def play(a,b,dice,seat,seed,pair,latency):
    g=Game(RULES,hands=dice)
    rng=stream(seed,pair,seat)
    players=(a,b)
    history=[]
    error=None
    while g.rewards is None:
        i=seat^g.seat
        view=get_view(g,rng.random())
        t=time.perf_counter_ns()
        try:
            action=check_action(players[i].decide(view),RULES.legal(g.history))
        except Fault as f:
            error=str(f)
            winner=1-i
            break
        finally:
            latency[i].append(time.perf_counter_ns()-t)
        history.append(action)
        g.step(action)
    if error is None: winner=0 if g.rewards[seat]==1 else 1
    return dict(actions=history,error=error,winner=winner)

def demand(ok,why):
    if not ok: raise ValueError(why)

def audit_hand(dice,seat,game):
    """Separate scoring implementation. Never executes strategies."""
    actions=game['actions']
    error=game['error']
    demand(type(actions)==list and len(actions)<=49,'行动数量错误')
    if error is None:
        demand(len(actions)>=2 and actions[-1]==0 and type(actions[-1]) is int,'缺少开骰')
        bids=actions[:-1]
    else:
        demand(error in FAULTS,'错误类型未知')
        bids=actions
    prev=12
    wild=True
    for a in bids:
        demand(type(a) is int and prev<a<=60,'非法叫法')
        prev=a
        if (a-1)%6==0: wild=False
    caller=len(bids)%2
    if error is not None:
        winner=1-caller
    else:
        q,f=divmod(bids[-1]-1,6)
        total=sum(d==f+1 or (wild and d==1) for hand in dice for d in hand)
        winner=1-caller if total>=q+1 else caller
    demand(type(game['winner']) is int and game['winner']==winner^seat,'胜者不一致')

def score(rows,seed,n):
    # Each row is the independent unit, containing two assignments of players.
    paired=[]
    byseat=[0,0]
    faults=[Counter(),Counter()]
    examples=[]
    for i,row in enumerate(rows):
        demand(i==row['pair'] and row['hands']==deal(seed,i),'发牌或序号不一致')
        demand(len(row['games'])==2,'未换座')
        wins=0
        for seat,g in enumerate(row['games']):
            audit_hand(row['hands'],seat,g)
            if g['error']: faults[1-g['winner']][g['error']]+=1
            if g['winner']==0:
                wins+=1
                byseat[seat]+=1
        paired.append(wins/2)
        if i<3: examples.append(row)
    demand(len(paired)==n and n>=2,'局数不符')
    avg=statistics.mean(paired)
    margin=1.96*statistics.stdev(paired)/math.sqrt(n)
    return dict(games=2*n,wins=sum(byseat),rate=avg,first=byseat[0]/n,second=byseat[1]/n,
                ci95=[max(0.,avg-margin),min(1.,avg+margin)],
                faults=[dict(f) for f in faults],clean=not any(faults)),examples

def block(p,ts):
    if not ts: return dict(actions=0)
    vals=sorted(ts)
    return dict(actions=len(ts),p50_ms=round(statistics.median(ts)/1e6,5),
                p99_ms=round(vals[math.ceil(.99*len(ts))-1]/1e6,5),
                max_ms=round(vals[-1]/1e6,5),worker_peak_MiB=round(p.peak/2**20,2) if p.peak else None)

def generate(players,seed,n,write):
    lat=[[],[]]
    h=hashlib.sha256()
    start=time.perf_counter()
    for i in range(n):
        hands=deal(seed,i)
        games=[play(*players,hands,seat,seed,i,lat) for seat in (0,1)]
        data=(dumps(dict(pair=i,hands=hands,games=games))+'\n').encode()
        h.update(data)
        if write: write(data)
    sec=time.perf_counter()-start
    return h.hexdigest(),dict(seconds=round(sec,4),games_per_second=round(2*n/sec,2),
                               latency=[block(p,v) for p,v in zip(players,lat)])

def read_log(folder,seed,n):
    with (folder/'games.jsonl').open() as f: return score((json.loads(line) for line in f),seed,n)

def match(a,b,seed,n,folder):
    from report import make
    demand(2<=n<=200000 and 0<=seed<2**64,'pairs 范围为 2 到 200000，seed 为无符号 64 位整数')
    with contextlib.ExitStack() as stack:
        players=[]
        for spec in (a,b):
            p=load_player(spec)
            stack.callback(p.close)
            players.append(p)
        folder.mkdir(exist_ok=False,parents=True)
        for i,p in enumerate(players):
            if isinstance(p,Submission): (folder/f'player{i}.py').write_bytes(p.src)
        with (folder/'games.jsonl').open('wb') as log:
            code,timing=generate(players,seed,n,log.write)
        stats,examples=read_log(folder,seed,n)
        out=dict(version=VERSION,created=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
                 config=dict(rules=vars(RULES),pairs=n,seed=seed,time_ms=TIMEOUT*1000,memory_watch=RSS_LIMIT,
                             max_source_bytes=MAX_BYTES),players=[p.meta for p in players],summary=stats,
                 timing=timing,engine=digest(),python=sys.version.split()[0],game_sha256=code)
        (folder/'result.json').write_text(json.dumps(out,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
        (folder/'report.html').write_text(make(out,examples))
        print('A 胜率 {:.2%}，95% 区间 [{:.2%}, {:.2%}]，共 {} 局，{:.0f} 局/秒'.format(
            stats['rate'],*stats['ci95'],stats['games'],timing['games_per_second']))
        print('无异常' if stats['clean'] else '存在判负，不可用于正式评测 '+str(stats['faults']))
        print((folder/'report.html').resolve())
        return out

def verify(folder,rerun=False):
    data=json.loads((folder/'result.json').read_text())
    cfg=data['config']
    demand(data['version']==VERSION and cfg['rules']==vars(RULES),'不匹配的规则版本')
    demand(data['engine']==digest(),'执行器指纹已变更')
    demand(sha((folder/'games.jsonl').read_bytes())==data['game_sha256'],'记录指纹不一致')
    stats,_=read_log(folder,cfg['seed'],cfg['pairs'])
    demand(stats==data['summary'],'汇总不一致')
    print('复核通过 · 发牌、换座、行动合法性、计分和配对统计一致')
    with contextlib.ExitStack() as stack:
        players=[]
        for i,m in enumerate(data['players']):
            if m['kind']=='python':
                file=folder/f'player{i}.py'
                demand(sha(file.read_bytes())==m['sha256'],'投稿指纹不一致')
                if not rerun: continue
                p=load_player(str(file))
            else:
                from players import PPO_NAMES
                demand(m['name'] in PPO_NAMES,'未登记的对手')
                p=load_player(m['name'])
            stack.callback(p.close)
            demand(p.meta['sha256']==m['sha256'],'模型指纹不一致')
            players.append(p)
        if rerun:
            code,_=generate(players,cfg['seed'],cfg['pairs'],None)
            demand(code==data['game_sha256'],'重跑记录不同')
            print('重新比赛通过 · 逐局 SHA-256 相同',code)
    return data

def check(spec):
    p=load_player(spec)
    try:
        rng=random.Random(147)
        for i in range(100):
            g=Game(rng=rng)
            for a in sorted(rng.sample(range(13,61), i%49)): g.step(a)
            view=get_view(g,rng.random())
            act=p.decide(view)
            demand(check_action(act,g.rules.legal(g.history))==p.decide(view),'相同输入重复执行不一致')
        print('检查通过 · 100 个局面，每个重复两次 · SHA-256',p.meta['sha256'])
    finally: p.close()

def main():
    p=argparse.ArgumentParser(description='DiceLab Challenge · 本机双人同牌换座赛')
    sub=p.add_subparsers(required=True,dest='task')
    s=sub.add_parser('check',help='检查单文件投稿')
    s.add_argument('file')
    s=sub.add_parser('match',help='两个 Python 投稿或内置 PPO，默认每副打两局')
    s.add_argument('--a',default='entry/strategy.py')
    s.add_argument('--b',default='full-17')
    s.add_argument('--seed',type=int,default=7129)
    s.add_argument('--pairs',type=int,default=1000)
    s.add_argument('--out',type=Path)
    s=sub.add_parser('verify',help='独立计分重验')
    s.add_argument('folder',type=Path)
    s.add_argument('--rerun',action='store_true',help='在隔离进程重新执行归档的投稿并校验逐局哈希')
    args=p.parse_args()
    if args.task=='check': check(args.file)
    elif args.task=='verify': verify(args.folder,args.rerun)
    else:
        out=args.out or HERE/'runs'/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        info=match(args.a,args.b,args.seed,args.pairs,out)
        if not info['summary']['clean']: return 2
    return 0

if __name__=='__main__':
    try: sys.exit(main())
    except (ValueError,Fault,OSError,ImportError) as e:
        print('未通过 ·',e,file=sys.stderr);sys.exit(1)
