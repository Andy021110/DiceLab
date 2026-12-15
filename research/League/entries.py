"""Accept only an intact frozen research receipt or a locally verified strategy card."""
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata
from contextlib import closing
from decimal import Decimal

ROOT = Path(__file__).resolve().parent
STUDIO = ROOT.parent / 'DiceLab-Research'
sys.path.insert(0, str(STUDIO))
import studio
from client import sha, encode, Participant, Fault
import lab
# Legacy public league.py and this program have separate entry points.
sys.path.insert(0, str(ROOT))

require = studio.demand


def name(s):
    require(studio.valid_id(s), '赛季名和项目编号仅接受英文、数字、下划线和短横线，最多 72 个字符。')
    return s


def plain(path):
    require(path.is_file() and not path.is_symlink(), '缺少普通文件 ' + path.name)
    return path


def readonly(path):
    db = sqlite3.connect(plain(path).as_uri()+'?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    db.execute("BEGIN")
    return closing(db)


def frozen(key, projects=STUDIO/'projects'):
    folder = projects / name(key)
    require(folder.is_dir() and not folder.is_symlink(), '找不到研究项目 ' + key)
    with readonly(folder/'study.sqlite') as db:
        cap, final = db.execute('SELECT cap,frozen FROM quota WHERE id=1').fetchone()
        require(final, key+' 还没有定稿。请完成试赛并在研究工具中确认定稿。')
        require(cap == studio.LIMIT, '需要使用统一的研究额度。')
        total, pending = db.execute(
            "SELECT sum(games),sum(status='pending') FROM jobs").fetchone()
        require(0 < total <= cap and not pending, '研究额度异常或仍有未完成的试赛。')
        f = json.loads(final)
        v, e = f['version'], f['experiment']
        require(type(v) is int and v > 0 and re.fullmatch('E[0-9]{4,6}', e)
                and f['replayed'] is True, '缺少已验证的定稿回执。')
        job = db.execute("SELECT * FROM jobs WHERE version=? AND experiment=? AND status='done'",
                         (v,e)).fetchone()
        require(job, '没有对应的已验证实验。')
        source, digest = db.execute('SELECT source,digest FROM versions WHERE v=?',(v,)).fetchone()
        require(sha(source)==digest==f['digest'] and plain(folder/f'v{v}.py').read_bytes()==source,
                '定稿源码已变化，拒绝参赛。')
        with readonly(folder/(e+'.sqlite')) as match:
            proof = studio.summary(match, job)
            actor = json.loads(lab.head(match)[0])['actors'][0]
            require(proof == json.loads(job['details']) and actor['sha256']==digest,
                    '定稿实验的版本或逐局记录不符。')
    return dict(project=key,version=v,digest=digest,experiment=e,proof=proof['hash'],
                budget=cap,used=total),source


def strict_object(fields):
    require(len(fields)==len(dict(fields)), '卡片含重复字段。')
    return dict(fields)


def parse_card(path):
    path=plain(path)
    require(path.suffix.lower()=='.json' and path.stat().st_size<=8192, '请选择下载的小型定稿 JSON 文件。')
    d=json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=strict_object)
    require(type(d) is dict and set(d)=={'schema','name','version','card','frozen'} and
            d['schema']=='dicelab.card.1' and d['frozen'] is True,
            '只接受浏览器中已定稿的策略卡。请先试赛、保存，再下载定稿。')
    require(type(d['version']) is int and 1<=d['version']<=999999 and
            isinstance(d['name'],str) and 1<=len(d['name'].strip())<=80 and
            all(unicodedata.category(c)[0]!='C' and c not in '\u2028\u2029' for c in d['name']),
            '请输入 1 至 80 字的策略名并选择有效版本。')
    c=d['card']
    require(type(c) is dict and set(c)=={'bid','threshold','only'}, '策略卡字段不匹配。')
    b,t,o=c['bid'],c['threshold'],c['only']
    require((b is None or type(b) is int and 13<=b<=60) and type(t) in (int,float)
            and 0<=t<=1 and type(o) is bool and not(o and b is None), '策略卡中的叫骰、开骰门槛或模式无效。')
    return d


def translate(c):
    # Only compiler-generated number, boolean and None tokens. No card name or arbitrary text.
    t=c['threshold']
    number=('0' if t==0 else '1' if t==1 else
            repr(t).replace('e-0','e-') if t<1e-6 else format(Decimal(str(t)), 'f'))
    return TEMPLATE.format(bid=c['bid'], threshold=number, only=c['only'])


def import_card(path, storage):
    d=parse_card(path)
    code=translate(d['card'])
    # Stable and scoped to the league; never write a browser draft over a research project.
    key='card-'+sha(code.encode())[:16]
    projects=storage/'cards'
    study=studio.Study(key, projects)
    def call(token, action, **args):
        return study.call(token, action, args)
    submitted=call('card-code','submit_strategy',code=code,note='浏览器策略卡，固定模板')
    v=submitted['version']
    status=call('card-test','run_experiment',version=v,scenario='probability',batch=1,games=100)
    require(status.get('status')=='done','卡片本机验证未通过，请回到试赛页修正。')
    call('card-final','finalize_strategy',version=v,experiment=status['experiment'])
    entry,source=frozen(key,projects)
    require(source==code.encode(), '本机验证回执与卡片不符。')
    entry.update(cardName=d['name'], cardVersion=d['version'])
    return entry,source


TEMPLATE = """def tails(p):
    mass = [1.0, 0, 0, 0, 0, 0]
    for i in range(1, 6):
        for k in range(i, 0, -1):
            mass[k] = mass[k] * (1 - p) + mass[k - 1] * p
        mass[0] = mass[0] * (1 - p)
    for k in range(4, -1, -1):
        mass[k] = mass[k] + mass[k + 1]
    return mass


def chance(o, action, plain, wild):
    face = (action - 1) % 6 + 1
    quantity = (action - 1) // 6 + 1
    extra = o["wild_active"] and face != 1
    need = quantity - o["my_dice"].count(face)
    if extra:
        need = need - o["my_dice"].count(1)
    if need > 5:
        return 0
    return (wild if extra else plain)[max(0, need)]


def decide(observation):
    bid = {bid}
    threshold = {threshold}
    only = {only}
    o = observation
    legal = o["legal_actions"]
    if only:
        return bid if bid in legal else 0
    if len(o["history"]) <= 1 and bid in legal:
        return bid
    plain, wild = tails(1 / 6), tails(1 / 3)
    if o["history"]:
        if len(legal) == 1 or chance(o, legal[1] - 1, plain, wild) < threshold:
            return 0
    best, score = legal[-1], -1
    for action in legal:
        if action:
            p = chance(o, action, plain, wild)
            if p > score:
                best, score = action, p
    return best
"""
