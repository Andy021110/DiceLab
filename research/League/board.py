"""A small offline document. It never executes uploaded scripts."""
from html import escape
import os
from urllib.parse import quote

from entries import ROOT
from season import read, arena

STYLE="""
*{box-sizing:border-box}
body{background:#f4f7fb;color:#192e49;margin:0;font:15px/1.65 system-ui,-apple-system,"PingFang SC",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1040px;margin:auto;padding:24px 28px 68px}
header,nav,.title,.person,.summary,.track,.links{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
nav{font-weight:650;font-size:14px;margin-bottom:30px;border-bottom:1px solid #dfe7f3;padding:0 0 16px}
nav strong{font-weight:850;font-size:20px;letter-spacing:-.6px;color:#225bc5}
a{color:#2457b7;text-decoration:none}a:hover{text-decoration:underline}
h1,h2,p{margin:0}h1{font-size:28px;letter-spacing:-.5px}h2{font-size:18px}small,p{color:#506683;font-size:14px}
em{font-style:normal;color:#115e52;background:#ddf4ed;padding:3px 9px;border-radius:6px;font-size:13px}
.links{justify-content:flex-start}.links a{font-size:14px;color:white;background:#295dcc;padding:8px 14px;border-radius:8px}
section,aside{border-radius:16px;border:1px solid #dce5f0;background:white;margin-top:20px;padding:24px}
.title{margin-bottom:12px}
.person{display:grid;grid-template-columns:32px minmax(146px,1fr) minmax(110px,1fr) 98px 84px;border-top:1px solid #e4ebf5;padding:16px 0}
.person b{overflow-wrap:anywhere}.person>strong{font-size:21px;color:#2157bc;text-align:right}
.person span{color:#546e90;font-weight:600}.track{background:#e1ecff;position:relative;overflow:hidden;border-radius:3px;height:10px}
.track i{background:#3c69d0;height:100%}.track:after{content:"";border-right:1px solid #fff;height:100%;position:absolute;left:50%}
.card{margin:14px 0 0;padding:14px 0 0;border-top:1px solid #dce5f0}.card>p{word-break:break-word}
.summary{font-weight:600;gap:8px}.summary b{font-size:16px}
summary{cursor:pointer;color:#2457b7;font-size:14px;font-weight:550}details{margin-top:9px}
.actions{display:flex;gap:8px;flex-wrap:wrap;margin:9px 0}.actions span{border:1px solid #e0e8f1;border-radius:8px;padding:7px 11px;color:#526984;background:#f7f9fc}
.actions .mine{border-color:#cbdffb;color:#1956b6;background:#edf4ff}.actions small{display:block;font-size:12px;color:inherit}
code{font:12px/1.5 ui-monospace,Menlo,monospace;overflow-wrap:anywhere;color:#556b87}aside{font-size:13px;line-height:1.8}aside p+p{margin-top:7px}
@media(max-width:690px){main{padding:14px 12px 38px}nav{margin-bottom:19px}h1{font-size:24px}section,aside{padding:15px}.person{grid-template-columns:19px minmax(70px,1fr) auto;gap:6px}.person>strong{grid-column:3;grid-row:1;font-size:18px}.person .track{grid-column:2}.person small{text-align:right;font-size:12px}.title{gap:4px}.summary{font-size:14px}.summary b{font-size:15px}}
@media print{body{background:white}section,aside{break-inside:avoid}nav,.links,summary{display:none}}
"""


def label(row):
    return row.get('cardName',row['project'])+' · V'+str(row.get('cardVersion',row['version']))


def action(a):
    return f'叫 {(a-1)//6+1} 个 {(a-1)%6+1}' if a else '开骰'


def play_info(folder, index, opponent, game):
    # The live submission never gets the other player's actual hand.
    import json
    from entries import readonly
    with readonly(folder/f'match-{index}-{opponent}.sqlite') as db:
        seed=json.loads(db.execute('SELECT manifest FROM slot').fetchone()[0])['spec']['seed']
    hands=arena.deal(seed,0)
    seats=['本方','对方']
    p=game['seat']
    acts=game['actions']
    track=''.join(f'<span class="{"mine" if i%2==p else ""}"><small>{i+1}　{seats[(i%2)^p]}</small>{action(a)}</span>'
                  for i,a in enumerate(acts))
    amount,face=divmod(acts[-2]-1,6)
    wild=not any(a%6==1 for a in acts[:-1])
    matches=sum(f==face+1 or wild and f==1 for hand in hands for f in hand)
    dice=lambda s:' '.join(map(str,hands[s]))
    return f"""<div class="actions">{track}</div>
    <p>本方骰子　{dice(p)}　　对方骰子　{dice(1-p)}</p>
    <p>{'1 点万能' if wild else '1 只算自己'}，全桌有 {matches} 个 {face+1}，{'达到' if matches>amount else '没达到'}所叫的 {amount+1} 个。本方{'输' if game['winner'] else '赢'}了这局。</p>"""


def render(folder,result):
    rows=result['rows']
    previous=result['previous']
    ranked={r['project']:escape(label(r)) for r in rows}
    index={r['project']:i for i,r in enumerate(read(folder/'schedule.json')['entries'])}
    prize=ranked[result['champion']]
    listing=''
    details=''
    for row in rows:
        me=ranked[row['project']]
        rate=row['wins']/row['games']
        listing+=f"""<a class="person" href="#p{row['rank']}"><span>{row['rank']}</span><b>{me}</b>
          <div class="track"><i style="width:{100*rate:.3f}%"></i></div><small>{row['wins']} / {row['games']} 胜</small>
          <strong>{rate:.2%}</strong></a>"""
        details+=f"""<section id="p{row['rank']}"><div class="title"><h2>{me}</h2>
          <small>冻结时用过 {row['used']:,} / {row['budget']:,} 局研究额度</small></div>"""
        for j,r in enumerate(row['results']):
            title='对阵 '+ranked[previous]+'　·　单列' if r['kind']=='champion' else escape(r['opponent'])
            half=r['games']//2
            details+=f"""<div class="card"><div class="summary"><b>{title}</b>
            <span>{r['wins']} / {r['games']} 胜　{r['wins']/r['games']:.2%}</span></div>
            <p>先手 {r['firstWins']} / {half} 胜　　后手 {r['secondWins']} / {half} 胜</p>
            <details><summary>查看第 1 局的具体动作和亮骰结果</summary>
            {play_info(folder,index[row['project']],j,r['example'])}
            <code>对局指纹　{r['hash']}</code></details></div>"""
        details+=f"""<details><summary>定稿和验证凭据</summary><code>项目　{escape(row['project'])}　V{row['version']}　{escape(row['experiment'])}<br>程序　{row['digest']}<br>试赛　{row['proof']}</code></details></section>"""
    other=('上届冠军 '+ranked[previous]+' 自动卫冕。挑战上届冠军的成绩单列。'
        if previous else '首季没有上届冠军。')
    first='唯一参赛者，仅登记基线' if len(rows)==1 else '本季第一'
    href=quote(os.path.relpath(ROOT.parents[1]/'DiceLab.html',folder),safe='/')
    scope='本机演练' if result['demo'] else '本机联赛'
    page=f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{scope} · {escape(result['season'])} · DiceLab</title><style>{STYLE}</style>
<main><nav><strong>DiceLab　/　{scope}</strong><a href="{href}#research">返回自主研究</a></nav>
<header><div><h1>{escape(result['season'])}　赛季榜</h1><p>{other}</p></div>
<div class="links"><a href="standings.json" download>下载榜单 JSON</a></div></header>
<section><div class="title"><h2>{first}　{prize}</h2><em>逐局计分已复核</em></div>
<p>只统计两位盲测对手，每人对每位打 {result['gamesPerOpponent']:,} 局。点击名字查看分项和首局回放。</p>
{listing}
<p>同一对手下，所有人使用相同的骰子和先后手安排。每副骰子交换座位打两次，两组学习记录互相独立。样本量和对手风格会影响名次。</p></section>
{details}
<aside><h2>如何核对这场比赛</h2><p>同分时先比较成绩较低的那组，再按赛前抽签决定。只有完整且计分通过的赛季才生成榜单。一次本地排名无法代表所有陌生对手。</p>
<p>赛前文件记录定稿指纹。陪练和发牌种子在定稿后生成。它们保存在本机，机器所有者能查看，无法据此证明防作弊。榜单只用于本机对照。</p>
<p><a href="commitment.json">赛前承诺</a>　<a href="schedule.json">赛后复核材料</a></p>
<code>{result['commitment']}</code></aside></main></html>"""
    path=folder/'index.html'
    path.write_text(page,encoding='utf8')
    return path

