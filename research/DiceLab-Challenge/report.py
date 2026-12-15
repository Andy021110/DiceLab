"""Generate a standalone, script-free audit card. No submission code is embedded."""
from html import escape as esc
from decimal import Decimal, ROUND_HALF_UP

def pct(x):
    return str((Decimal(str(x))*100).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP))+'%' 

def make(r,examples):
    def hand(values):
        spaces={1:[5],2:[3,7],3:[3,5,7],4:[1,3,7,9],5:[1,3,5,7,9],6:[1,3,4,6,7,9]}
        return ''.join('<span class="die" aria-label="%d" style="color:%s">%s</span>' % (v,'#b7452b' if v in (1,4) else '#172e2e',
            ''.join('<i style="grid-area:%d / %d"></i>'%((n-1)//3+1,(n-1)%3+1) for n in spaces[v])) for v in values)
    a,b=r['players']
    s=r['summary']
    c=r['config']
    t=r['timing']
    code=r['game_sha256']
    def ratebar(name,ratio):
        return f'<div class="bar"><b>{name}</b><div class="base"><div style="width:{100*ratio:.5f}%"></div></div><strong>{pct(ratio)}</strong></div>'
    def game_info(idx,g):
        moves=[]
        for i,x in enumerate(g['actions']):
            m='开骰' if x==0 else f'{(x-1)//6+1} 个 {(x-1)%6+1}'
            who='AB'[(idx+i)%2]
            moves.append(f'<span class="{who}">{who}　{m}</span>')
        if g['error']: moves.append(f'<span>判负 · {esc(g["error"])}</span>')
        return f'<div class="line"><strong>{"AB"[idx]} 先</strong><div>{"".join(moves)}</div><b>{"AB"[g["winner"]]} 胜</b></div>'
    def sample(d):
        j=d['pair']
        return f'''<details {'open' if j==0 else ''}><summary>第 {j+1} 副 · 同一副骰子，交换座位</summary>
            <div class="hands"><div>先手 {hand(d["hands"][0])}</div><div>后手 {hand(d["hands"][1])}</div></div>
            {game_info(0,d["games"][0])}{game_info(1,d["games"][1])}</details>'''
    def details(i):
        m=r['players'][i]
        l=t['latency'][i]
        peak=l.get('worker_peak_MiB')
        v=f'{peak} MiB' if peak is not None else '主进程'
        return f'''<div class="detail"><b>{"AB"[i]}　{esc(m["name"])}</b><p>决策 {l['actions']:,} 次　·　P99 {l.get("p99_ms","—")} ms　·　{v}</p>
            <small>判负 {sum(s["faults"][i].values())} 局　{esc(str(s["faults"][i])) if s["faults"][i] else ""}</small><code>{m["sha256"]}</code></div>'''
    note='胜率按两种座位等权计算，区间按独立骰子对估算，只反映固定策略的发牌与选招波动。'
    if a['name']=='response17.py':
        note+=' A 使用专门为公开模型 full-17 求解的回应表，属于校准样例。'
    status='逐局计分复核通过' if s['clean'] else '有异常判负，成绩仅供排查'
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>双人试赛 · DiceLab</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f4f3ee;color:#172e2e;font:15px/1.65 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;font-variant-numeric:tabular-nums}}main{{max-width:930px;margin:auto;padding:25px 22px 54px}}header,.line,.hands,.hands>div,.bar,.cards{{display:flex;align-items:center;gap:14px}}header{{justify-content:space-between;padding:0 0 18px;font-weight:660}}header span,small,code,p{{font-size:13px;color:#50655e;font-weight:400}}article{{background:#143c38;color:#fff;border-radius:18px;padding:30px;display:grid;grid-template-columns:1fr 1fr;gap:18px}}article h1{{grid-column:1/-1;margin:0;font-size:21px;overflow-wrap:anywhere}}article h1>span{{display:inline-block;max-width:100%}}article strong{{font-size:clamp(47px,8vw,70px);line-height:1.2;display:block;letter-spacing:-2px;color:#ffdf99}}article p,article small{{color:#cae6de;margin:4px 0}}.base{{flex:auto;position:relative;background:#51716b;height:9px;border-radius:9px;overflow:hidden}}.base>div{{background:#f6cd80;height:100%}}.base:after{{content:"";position:absolute;left:50%;top:0;height:100%;border-left:1px solid white}}.bar{{font-size:14px;margin:10px 0}}.bar strong{{font-size:16px;letter-spacing:0;color:white;text-align:right;min-width:70px}}.stats{{align-self:center}}.cards{{margin:14px 0;align-items:stretch}}.cards>div,details{{flex:1;padding:16px 19px;background:#fff;border:1px solid #e1e4dc;border-radius:14px;min-width:0}}.cards strong{{display:block;font-size:25px}}h2{{font-size:20px;margin:26px 0 12px}}details{{margin-bottom:8px}}summary{{font-weight:600;cursor:pointer}}.hands{{padding:18px 0 13px;flex-wrap:wrap;gap:10px 30px}}.hands>div{{gap:6px;font-size:13px}}.die{{background:#fffaf1;border:1px solid #ded6c8;box-shadow:0 2px #dfd9cc;border-radius:7px;width:29px;height:29px;padding:5px;display:grid;grid-template:repeat(3,1fr)/repeat(3,1fr);gap:1px}}i{{background:currentColor;border-radius:50%}}.line{{margin:8px 0;font-size:13px}}.line>div{{flex:1;display:flex;gap:5px;flex-wrap:wrap}}.line span{{background:#f2dfd8;padding:4px 10px;border-radius:6px}}.line .A{{color:#095244;background:#e0f1e9}}.line .B{{color:#845d27;background:#fcf1d9}}.detail,code{{overflow-wrap:anywhere}}code{{display:block;font:12px/1.55 monospace;margin-top:8px}}p{{margin:8px 0}}a{{color:#07594e}}@media(max-width:670px){{article{{grid-template-columns:1fr;padding:21px}}article h1{{font-size:18px}}article h1 small{{font-size:11px}}main{{padding:16px 12px}}.cards{{flex-wrap:wrap;gap:6px}}.cards>div{{padding:12px}}.cards strong{{font-size:16px}}.cards small{{font-size:12px}}.cards>div:nth-child(2){{flex:1.3}}.cards .detail{{flex-basis:100%}}header span{{font-size:11px}}}}
</style><main><header>DiceLab　/　双人试赛 <span>{esc(r['created'][:10])} · {status}</span></header>
<article><h1><span>A　{esc(a['name'])}</span>　<small>VS</small>　<span>B　{esc(b['name'])}</span></h1>
<div><small>A 总胜率</small><strong>{pct(s['rate'])}</strong><p>约 95% 区间　{pct(s['ci95'][0])} – {pct(s['ci95'][1])}</p></div>
<div class="stats">{ratebar('A 先手',s['first'])}{ratebar('A 后手',s['second'])}<small>白线标出 50%　·　每副骰子打两局</small></div></article>
<div class="cards"><div><small>独立骰子对</small><strong>{c['pairs']:,}</strong></div><div><small>A 胜 / 总局数</small><strong>{s['wins']:,} / {s['games']:,}</strong></div><div><small>对局吞吐</small><strong>{t['games_per_second']:,.0f} 局/秒</strong></div></div>
<p>{note}</p><h2>换座回放</h2>
{''.join(sample(d) for d in examples)}
<h2>参赛文件与核验</h2><div class="cards">{details(0)}{details(1)}</div>
<p>每人五骰 · 三个起叫 · 叫过 1 后取消万能 · 随机种子 {c['seed']} · 对局与日志写入 {t['seconds']:.2f} 秒</p>
<p>计时从双方就绪开始。独立进程包含请求通信，内置 PPO 在主进程运行。两者延迟不可直接用于比较算法效率。</p>
<p><a href="result.json">汇总 JSON</a>　 <a href="games.jsonl" download>下载逐局记录</a>　 ·　逐局文件 SHA-256</p><code>{code}</code></main></html>"""
