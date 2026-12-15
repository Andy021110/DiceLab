"""DiceLab research tools. Single-user local host, no network access or model credentials."""
import sys, re, os, json, sqlite3, fcntl, argparse, contextlib, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ADAPT = (HERE.parent / 'DiceLab-Adaptive-v1').resolve()
sys.path.insert(0, str(ADAPT))
from benchmark_bridge import lab, COACHES, Coach, BENCHMARKS
from client import Participant, EntryError, Fault, encode, sha
from match import config

LIMIT = 1_000_000
PROB = '../DiceLab-Challenge/examples/probability.py'
POOLS = {'ppo': '本局全部叫骰 · 17', 'probability': '概率型 · 50%', 'switch': '中途换招',
         'unseen29': '本局全部叫骰 · 29', 'mirror': '自适应陪练', **COACHES}
RULES = """研究双人五骰。每方各五颗独立公平六面骰。首次至少叫 3 个，后续增加数量或同量提高点数。编号 (数量-1)*6+点数 严格递增，例如 3 个 5 是 17，4 个 1 是 19。0 表示开骰，首叫不能开。开骰时若全桌达到最后一次叫骰的数量，叫骰者赢，否则开骰者赢。1 最初万能，一旦有人叫 1，从这次开始本局 1 只算自己。每局独立发骰，平衡先手。
交一份 UTF-8 Python 程序，最多 64 KiB。静态程序只实现 decide(observation) 返回 legal_actions 中的原生整数。observation 含 my_dice, history（每项 player,quantity,face）, legal_actions, player_id, wild_active, random_unit。
自适应程序另外实现 initialize() 返回记忆，begin_game(memory, context) 在看牌前返回本局计划，update(memory, game_state, result) 返回新记忆。三个函数都必须返回可序列化字典。context 有 player_id, random_unit。decide 读 observation["memory"] 和 ["game_state"]，仅 update 的返回值延续到下一局。result 仅有 player_id,my_dice,actions（末项0）,won。记忆≤256KiB，计划≤8KiB。可用可选整数 tag 0..255 标记本局计划。
只允许顶层普通函数。禁 import、类、全局变量、嵌套函数、默认参数、文件、网络、print。可用内置 len,min,max,sum,range,sorted,abs,int,list,dict,float,enumerate，常用列表操作和预置 math.sqrt/log/comb。每步50毫秒。先投稿，申请实验，再依据反馈选择是否改版。相同场景、批次号和局数会复用相同骰局。中途换招从可看本局全部叫骰的 17 号模型换为概率策略。五位教练需本机 Node.js 18+，每个实验重置记忆。研判前 32 局观察，从第 33 局锁定打法，所有对局计分。应变每局结束后根据公开动作重新评估打法。公开开发陪练 A 到 F 共 18 位，每场固定 64 局。每场重新开始记忆，每 4 局一段。原有 10 个场景每场 100 至 5000 偶数局。一局计一次，研究预算与正式赛分离。定稿只可选验证成功的版本，定稿后停止研究。"""

def tool(name, description, **args):
    props = {k:({'type':'string','enum':list(POOLS)} if k=='scenario' else {'type':v})
             for k,v in args.items()}
    return {'type':'function','function':{'name':name,'description':description,
             'parameters':{'type':'object','properties':props,'required':list(props),'additionalProperties':False}}}

TOOLS = [
    tool('get_rules','读取规则、参赛接口与公开实验场景。'),
    tool('get_budget','读取研究额度、版本、定稿及任务编号。'),
    tool('submit_strategy','提交完整 Python 源码与本次改动说明，验证后返回版本。',code='string',note='string'),
    tool('run_experiment','申请实验。公开开发陪练 games 固定 64，原场景取偶数 100 至 5000，batch 取 1 至 99999。',version='integer',scenario='string',games='integer',batch='integer'),
    tool('get_results','读取该实验总成绩、分段胜率和公开的开骰统计。',experiment='string'),
    tool('finalize_strategy','指定已成功实验的编号及匹配的版本，锁定最终程序。',experiment='string',version='integer')
]
SCHEMA = {t['function']['name']:t['function']['parameters']['properties'] for t in TOOLS}

def demand(ok, why):
    if not ok:
        raise ValueError(why)

def valid_id(x):
    return type(x) is str and re.fullmatch('[A-Za-z0-9_-]{1,72}',x) is not None

def connect(path):
    db=sqlite3.connect(str(path),timeout=30)
    db.row_factory=sqlite3.Row
    return db

def write_once(path,data):
    if path.exists():
        demand(not path.is_symlink() and path.read_bytes()==data, '归档文件已变化')
        return
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)

def summary(db,job):
    rec=lab.verify(db)
    demand(rec['status']=='finished' and rec['games']==job['games'],'未完成实验')
    n=rec['games']
    width=4 if job['scenario'] in BENCHMARKS else 100 if n>=1000 else max(10,n//10)
    pts=[]; openings={}; first_wins=first_n=0
    for index,body in db.execute('SELECT i,body FROM games ORDER BY i'):
        row=json.loads(body)
        me=row['winner']==0
        if index%width==0:
            pts.append([0,0,0,0])
        v=pts[-1]
        v[0]+=1;v[1]+=int(me)
        v[2]+=int(row['tags'][0]==0)
        v[3]+=int(row['tags'][0] is not None)
        if row['seat']==0:
            first_wins+=me;first_n+=1
            actions=row['actions']
            a=openings.setdefault(str(actions[0]),[0,0,0])
            a[0]+=1;a[1]+=int(actions[1]==0);a[2]+=int(me)
    stats={k:job[k] for k in ('experiment','version','scenario','batch','games')}
    stats.update(wins=rec['wins_A'],hash=rec['hash'],first=[first_wins,first_n],
                 blocks=pts,openings=openings,verified=True)
    return stats

class Study:
    def __init__(self,key,root=None,limit=LIMIT):
        demand(valid_id(key),'项目名不合法')
        demand(type(limit) is int and 0<limit<=LIMIT,'研究额度不合法')
        self.name=key
        self.path=(root or HERE/'projects')/key
        demand(not self.path.is_symlink(),'项目目录无效')
        self.path.mkdir(parents=True,exist_ok=True)
        self.ledger=self.path/'study.sqlite'
        with contextlib.closing(connect(self.ledger)) as db, db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS quota(id INTEGER PRIMARY KEY, cap INTEGER, frozen TEXT);
            CREATE TABLE IF NOT EXISTS versions(v INTEGER PRIMARY KEY,digest TEXT UNIQUE,mode TEXT,note TEXT,source BLOB);
            CREATE TABLE IF NOT EXISTS calls(token TEXT PRIMARY KEY, fingerprint TEXT, result TEXT);
            CREATE TABLE IF NOT EXISTS jobs(experiment TEXT PRIMARY KEY, version INTEGER, scenario TEXT,batch INTEGER,games INTEGER,status TEXT,details TEXT,UNIQUE(version,scenario,batch,games));
            """)
            db.execute('INSERT OR IGNORE INTO quota VALUES(1,?,NULL)',(limit,))
    def source(self,v):
        demand(type(v) is int and 0<v<1000000,'版本号不合法')
        return self.path/f'v{v}.py'
    def runfile(self,eid):
        demand(valid_id(eid),'实验编号不合法')
        return self.path/(eid+'.sqlite')
    def budget(self,db):
        quota=db.execute('SELECT * FROM quota WHERE id=1').fetchone()
        jobs=[dict(x) for x in db.execute('SELECT experiment,version,scenario,batch,games,status FROM jobs ORDER BY rowid')]
        used=sum(j['games'] for j in jobs if j['status']!='pending')
        reserved=sum(j['games'] for j in jobs if j['status']=='pending')
        return dict(limit=quota['cap'],used=used,reserved=reserved,available=quota['cap']-used-reserved,
                    final=json.loads(quota['frozen']) if quota['frozen'] else None,
                    versions=[dict(r) for r in db.execute('SELECT v,digest,mode,note FROM versions ORDER BY v')],experiments=jobs)
    def submit(self,db,code,note):
        raw=code.encode()
        demand(0<len(raw)<=65536 and 0<len(note.strip())<=140,'源码限 64 KiB，说明限 1 至 140 字')
        digest=sha(raw)
        row=db.execute('SELECT v,mode FROM versions WHERE digest=?',(digest,)).fetchone()
        if row:
            return dict(version=row['v'],mode=row['mode'],digest=digest)
        v=db.execute('SELECT COALESCE(MAX(v),0)+1 FROM versions').fetchone()[0]
        with tempfile.TemporaryDirectory(dir=self.path) as tmp:
            trial=Path(tmp)/'submission.py'
            trial.write_bytes(raw)
            with contextlib.closing(Participant(str(trial))) as p:
                mem=p.initial()
                state=p.begin(mem,{'player_id':0,'random_unit':0.5})
                if 'tag' in state:
                    demand(type(state['tag']) is int and 0<=state['tag']<256,'tag 只能为 0..255 的整数')
                mode=p.kind
        db.execute('INSERT INTO versions VALUES(?,?,?,?,?)',(v,digest,mode,note,raw))
        return dict(version=v,mode=mode,digest=digest)
    def materialize(self,db,v):
        row=db.execute('SELECT source,digest FROM versions WHERE v=?',(v,)).fetchone()
        demand(row is not None and sha(row['source'])==row['digest'],'版本不存在或校验失败')
        path=self.source(v)
        write_once(path,row['source'])
        return os.path.relpath(path,ADAPT)
    def book(self,db,version,scenario,batch,games):
        demand(scenario in POOLS and 1<=batch<=99999,'研究场景或批次不合法')
        if scenario in BENCHMARKS:
            demand(games==64,'公开开发陪练每场固定打 64 局。')
        else:
            demand(100<=games<=5000 and games%2==0,'该场景须为 100 至 5000 的偶数局。')
        self.materialize(db,version)
        row=db.execute('SELECT * FROM jobs WHERE version=? AND scenario=? AND batch=? AND games=?',
                       (version,scenario,batch,games)).fetchone()
        if row:return dict(row)
        b=self.budget(db)
        demand(games<=b['available'],'研究预算不足')
        if scenario in COACHES:
            # Check local runtime and assets before reserving any research quota.
            with contextlib.closing(Coach(scenario)):
                pass
        eid='E%04d'%(1+len(b['experiments']))
        db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,NULL)',(eid,version,scenario,batch,games,'pending'))
        return dict(db.execute('SELECT * FROM jobs WHERE experiment=?',(eid,)).fetchone())
    def simulate(self,db,job,until=None):
        path=self.runfile(job['experiment'])
        scene=job['scenario']
        other=scene if scene in COACHES else {'ppo':'full-17','switch':'full-17','probability':PROB,
               'unseen29':'full-29','mirror':'examples/learner.py'}[scene]
        switch=scene=='switch'
        seed=int(sha(encode(['research-v1',scene,job['batch']]))[:15],16)
        src=self.materialize(db,job['version'])
        cfg=config(src,other,job['games'],seed,job['games']//2 if switch else None,PROB if switch else None)
        with lab.prepare(cfg) as (actors,manifest),contextlib.closing(connect(path)) as match:
            if not match.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='slot'").fetchone():
                lab.initialize(match,manifest)
            else:
                lab.verify(match)
            try:
                lab.advance(match,actors,manifest,until,batch=4 if scene in BENCHMARKS else 100)
            except ValueError as exc:
                if str(exc).startswith('tag '):
                    raise Fault(str(exc)) from exc
                raise
            if until is not None and until<job['games']:return None
            return summary(match,job)
    def call(self,token,name,args):
        demand(valid_id(token),'请求编号不合法')
        demand(type(name) is str and name in SCHEMA,'未知工具')
        schema=SCHEMA[name]
        demand(type(args) is dict and set(args)==set(schema),'参数不匹配')
        for k,v in args.items():
            demand(type(v) is (int if schema[k]['type']=='integer' else str),'参数类型错误 '+k)
        if name=='get_rules':return {'rules':RULES,'pools':POOLS}
        with contextlib.closing(connect(self.ledger)) as db:
            if name=='get_budget':return self.budget(db)
            if name=='get_results':
                r=db.execute('SELECT status,details FROM jobs WHERE experiment=?',(args['experiment'],)).fetchone()
                demand(r is not None,'实验不存在')
                return dict(status=r['status'],data=json.loads(r['details']) if r['details'] else None)
            fp=sha(encode([name,sorted(args.items())]))
            with db:
                db.execute('BEGIN IMMEDIATE')
                old=db.execute('SELECT * FROM calls WHERE token=?',(token,)).fetchone()
                if old:
                    demand(old['fingerprint']==fp,'同一请求编号的参数发生变化')
                    if old['result']:return json.loads(old['result'])
                else:
                    db.execute('INSERT INTO calls VALUES(?,?,NULL)',(token,fp))
                budget=self.budget(db)
                if name=='submit_strategy':
                    demand(not budget['final'],'项目已定稿')
                    result=self.submit(db,**args)
                elif name=='finalize_strategy':
                    demand(not budget['final'] and not budget['reserved'],'项目已定稿或存在待完成的实验')
                    row=db.execute("SELECT * FROM jobs WHERE experiment=? AND version=? AND status='done'",
                                   (args['experiment'],args['version'])).fetchone()
                    demand(row is not None,'请使用实验成功的对应版本')
                    self.materialize(db,args['version'])
                    with contextlib.closing(connect(self.runfile(args['experiment']))) as match:
                        receipt=lab.verify(match,True)
                    demand(receipt['hash']==json.loads(row['details'])['hash'],'实验记录不符')
                    digest=sha(self.source(args['version']).read_bytes())
                    result=dict(args,digest=digest,replayed=True)
                    db.execute('UPDATE quota SET frozen=? WHERE id=1',(json.dumps(result),))
                else:
                    demand(not budget['final'] or old,'项目已定稿')
                    job=self.book(db,**args)
                    result=None
                if result is not None:
                    db.execute('UPDATE calls SET result=? WHERE token=?',(json.dumps(result),token))
            if result is not None:
                if name=='submit_strategy':self.materialize(db,result['version'])
                return result
            eid=job['experiment']
            with (self.path/(eid+'.lock')).open('a') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX)
                job=dict(db.execute('SELECT * FROM jobs WHERE experiment=?',(eid,)).fetchone())
                if job['status']=='pending':
                    try:
                        data=self.simulate(db,job)
                        status='done'
                    except (Fault,EntryError) as exc:
                        data={'error':str(exc)[:180]}
                        status='failed'
                    with db:
                        db.execute('UPDATE jobs SET status=?, details=? WHERE experiment=?',
                                   (status,json.dumps(data),eid))
                else:
                    data=json.loads(job['details']);status=job['status']
                result=dict(experiment=eid,status=status,games=job['games'],version=job['version'])
                if status=='done':result['wins']=data['wins']
                else:result['error']=data['error']
                with db:db.execute('UPDATE calls SET result=? WHERE token=?',(json.dumps(result),token))
                return result

    def export(self):
        with contextlib.closing(connect(self.ledger)) as db:
            data=self.budget(db)
            for v in data['versions']:
                source=db.execute('SELECT source FROM versions WHERE v=?',(v["v"],)).fetchone()[0]
                demand(sha(source)==v['digest'],'版本摘要错误')
                v['source']=source.decode()
            for j in data['experiments']:
                if j['status']=='done':
                    with contextlib.closing(connect(self.runfile(j['experiment']))) as m:
                        actual=summary(m,j)
                    recorded=json.loads(db.execute('SELECT details FROM jobs WHERE experiment=?',(j['experiment'],)).fetchone()[0])
                    demand(actual==recorded,'记录与汇总不一致')
                    j.update(actual)
            return {'schema':'dicelab.research.1','project':self.name,**data}

def invoke(study,request):
    try:
        return {'ok':True,'value':study.call(request['id'],request['name'],request['arguments'])}
    except (KeyError,ValueError,TypeError,OverflowError,Fault,EntryError,OSError,sqlite3.Error) as e:
        return {'ok':False,'error':str(e)[:240]}

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('project')
    cli.add_argument('mode',choices=['tools','stdio','export','status'])
    opt=cli.parse_args()
    if opt.mode=='tools':print(json.dumps(TOOLS,ensure_ascii=False,indent=2));sys.exit()
    study=Study(opt.project)
    if opt.mode=='stdio':
        for line in sys.stdin:
            try:response=invoke(study,json.loads(line))
            except ValueError:response={'ok':False,'error':'invalid JSON'}
            print(json.dumps(response,ensure_ascii=False),flush=True)
    elif opt.mode=='export':
        out=study.path/'report.json'
        out.write_text(json.dumps(study.export(),ensure_ascii=False,indent=2))
        print(out.relative_to(HERE))
    else:print(json.dumps(study.call('status','get_budget',{}),ensure_ascii=False,indent=2))
