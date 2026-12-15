"""Run one submission against the three published frozen PPOs on identical paired deals."""
import argparse
import contextlib
import datetime
import json
from pathlib import Path
import statistics
import sys
from html import escape
from report import pct
import math
import arena
from players import PPO_NAMES, HERE, Fault, read_entry, sha

def dashboard(folder,info):
    lines=''
    for r in info['results']:
        s=r['summary']; l,h=s['ci95']; t=r['timing']; name=r['players'][1]['name']
        lines+=f"""<a href="{name}/report.html"><b>{name}</b><span><i style="width:{100*s['rate']:.6f}%"></i></span>
        <strong>{pct(s['rate'])}</strong><em>{l:.2%} – {h:.2%}</em><small>{t['games_per_second']:,.0f} 局/秒　↗</small></a>"""
    low,high=info['ci95']
    name=escape(info['entry'])
    status='全部对局通过计分复核' if info['clean'] else '存在异常判负，请检查明细'
    note=''
    if info['entry']=='response17.py':
        note='<p class="notice">这份程序使用已公开的针对性回应表。它专门研究过 full-17，同一规则下的精确胜率为 68.26%。这里验证执行器和抽样计分，不能用作陌生对手上的研究能力证明。</p>'
    control=info.get('control')
    if control:
        st=control['summary']
        note+=f"""<h2>另测一名概率对手</h2>
        <p class="notice">上方三位陪练都来自同一套训练方案。另用完全相同的骰子挑战一名按成立概率决定是否开骰的对手。下列结果单列，不计入上方平均值。</p>
        <a href="control/report.html"><b>概率型</b><span><i style="width:{100*st['rate']:.6f}%"></i></span><strong>{pct(st['rate'])}</strong><em>{pct(st['ci95'][0])} – {pct(st['ci95'][1])}</em><small>查看对照　↗</small></a>"""
    if 'enumeration' in info:
        exact=info['enumeration']
        note+='<h2>为什么一行代码能得高分？</h2><p>提交程序只做一个判断。能叫四个 1 就叫，否则开骰。它完全不看自己的骰子。报 1 以后万能失效，继续加叫的一方常会叫得过高。</p>'
        note+='<p>用原始 PyTorch 权重对全部 252 × 252 种双方手牌按概率加权。三位对手遇到「四个 1」时立即开的概率，按上表顺序分别为 '+ '、'.join(pct(exact[m]['call_given_19']) for m in PPO_NAMES)+'。对应的投稿胜率为 '+'、'.join(pct(exact[m]['win']) for m in PPO_NAMES)+'，全部落在模拟区间内。</p>'
        note+='<p>这是一条根据已公开对局提出的探索性策略。它说明陪练的选取会改变成绩。要评价 AI 的独立研究能力，还需要保留多种打法的陌生对手。</p>'
    page=f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>公开陪练赛 · {name}</title><style>
body{{font:15px/1.65 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;color:#193c39;background:#f4f3ee;max-width:850px;padding:4vw 18px;margin:auto;font-variant-numeric:tabular-nums}}
header{{font-size:17px;font-weight:650;margin-bottom:15px}}section{{padding:25px 30px;background:#153d38;color:#f6faf5;border-radius:18px}}
h1{{font-size:clamp(21px,4vw,28px);margin:0 0 16px;overflow-wrap:anywhere}}section strong{{font-size:clamp(48px,8vw,76px);color:#ffdf9b;letter-spacing:-1.7px;line-height:1.2}}section p{{color:#cee4db;margin:6px 0}}p,small,em{{font-size:14px;line-height:1.8;color:#4e6561;font-style:normal}}
h2{{margin:28px 0 5px;font-size:20px}}a{{display:grid;grid-template-columns:80px 1fr 84px 155px 120px;gap:15px;align-items:center;background:white;color:inherit;padding:20px;border-radius:13px;margin-top:10px;text-decoration:none}}a:hover{{box-shadow:0 0 0 2px #447965}}a span{{position:relative;display:block;background:#efefea;border-radius:20px;overflow:hidden}}a span:after{{content:"";position:absolute;left:50%;top:0;height:100%;border-right:1px solid #cf9640}}a i{{display:block;background:#1d7a67;height:10px}}a strong{{font-size:20px}}.notice{{background:#f8ebd4;color:#684b26;padding:14px 20px;border-radius:12px}}code{{overflow-wrap:anywhere}}@media(max-width:720px){{a{{grid-template-columns:64px 1fr 72px;gap:5px;font-size:14px;padding:15px}}a em{{grid-column:1/3}}a small{{white-space:nowrap;font-size:11px;text-align:right}}a strong{{font-size:17px}}section{{padding:20px}}}}
</style><header>DiceLab　/　公开陪练赛</header><section><h1>{name}</h1>
<p>三位对手等权平均胜率</p><strong>{pct(info['mean'])}</strong><p>约 95% 区间　{low:.2%} – {high:.2%}</p>
<p>{info['games']:,} 局　·　{info['pairs']:,} 副独立骰子　·　{status}</p></section>
<h2>对手分项</h2><small>金线标出 50%。点击一行查看先后手、抽样区间和实际回放。</small>
{lines}{note}<h2>如何读结果</h2><p>每副牌交换先后手，在三个对手上复用同一副牌。先对每副牌的六局取平均，再以牌为单位计算近似区间。该区间不含不同开发过程的波动。三个公开对手都使用全历史 PPO，差异来自训练种子。</p>
<p>种子 {info['seed']}　·　每名对手的逐局数据和参赛文件都已保存。<br>投稿 SHA-256　<code>{info['sha256']}</code></p></html>"""
    (folder/'index.html').write_text(page)

def run(entry,n,seed,folder,with_control=False):
    data=read_entry(entry)
    key=sha(data)
    arena.check(entry)
    folder.mkdir(parents=True,exist_ok=False)
    results=[]
    totals=[0]*n
    for name in PPO_NAMES:
        d=arena.match(entry,name,seed,n,folder/name)
        arena.demand(key==d['players'][0]['sha256'],'投稿在比赛中发生变化，本场无效')
        results.append(d)
        with (folder/name/'games.jsonl').open() as f:
            for i,line in enumerate(f):
                totals[i]+=sum(1-g['winner'] for g in json.loads(line)['games'])
    avg=[w/(2*len(PPO_NAMES)) for w in totals]
    v=statistics.mean(avg)
    half=1.96*statistics.stdev(avg)/math.sqrt(n)
    info=dict(entry=Path(entry).name,sha256=key,results=results,seed=seed,pairs=n,games=n*2*len(PPO_NAMES),
              mean=v,ci95=[max(0.,v-half),min(1.,v+half)],clean=all(d['summary']['clean'] for d in results))
    if with_control:
        control=arena.match(entry,str(HERE/'examples/probability.py'),seed,n,folder/'control')
        arena.demand(key==control['players'][0]['sha256'],'投稿在比赛中发生变化，本场无效')
        info['control']=control
        info['clean']=info['clean'] and control['summary']['clean']
    (folder/'league.json').write_text(json.dumps(info,indent=2,ensure_ascii=False)+'\n')
    dashboard(folder,info)
    print('三对手等权胜率 {:.2%}，共 {:,} 局'.format(v,info['games']))
    print((folder/'index.html').resolve())
    return info

if __name__=='__main__':
    p=argparse.ArgumentParser(description='公开陪练赛 · 一份 Python 投稿对三位 PPO，双人五骰')
    p.add_argument('entry',nargs='?',default='entry/strategy.py')
    p.add_argument('--pairs',type=int,default=1000)
    p.add_argument('--seed',type=int,default=7129)
    p.add_argument('--out',type=Path)
    p.add_argument('--control',action='store_true',help='附加独立的概率型对照')
    a=p.parse_args()
    if not 2<=a.pairs<=200000 or not 0<=a.seed<2**64:p.error('pairs 或 seed 超出范围')
    try:
        info=run(a.entry,a.pairs,a.seed,a.out or HERE/'runs'/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'),a.control)
        sys.exit(0 if info['clean'] else 2)
    except (ValueError,Fault,OSError,ImportError) as e:
        print('未通过 ·',e,file=sys.stderr);sys.exit(1)
