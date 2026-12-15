"""Pack local checkpoints, observed data, and an offline browser inference runtime."""
from pathlib import Path
import torch, json, base64
import numpy as np
from .policy import load_policy
from .evaluate import SEEDS,HISTORY

def read(p):
    return json.loads(p.read_text())
def export(root=Path('results'),web=Path('web')):
    labels={'full':'本局全部叫骰','two':'最近 2 次叫骰','last':'最近 1 次叫骰'}
    names={'random':'随机叫骰','prob':'概率型 · 50%','trust':'信任型 · 23%','skeptic':'怀疑型 · 69%','blind':'不看手牌'}
    models=[];runs=[];weights={}
    def add(model_id,where,label,seed,episodes):
        m=load_policy(where)
        info=dict(id=model_id,label=label,episodes=episodes,history=m.config['history'],seed=seed)
        names[model_id]=label
        weights[model_id]={k:base64.b64encode(t.numpy().astype('<f4').tobytes()).decode() for k,t in m.state_dict().items()}
        models.append(info)
        return info
    hardware=set()
    for seed in SEEDS:
        for h in HISTORY:
            i=f'{h}-{seed}'
            f=root/i
            if not (f/'final.pt').exists():continue
            config=read(f/'config.json')
            hardware.add(config['hardware'])
            trace=[json.loads(row) for row in (f/'trace.jsonl').read_text().splitlines()]
            info=add(i,f/'final.pt',f'{labels[h]} · {seed}',seed,trace[-1]['episodes'])
            runs.append(dict(**info,trace=[{k:round(v,7) if isinstance(v,float) else v for k,v in r.items()
                                            if k in ('episodes','win_rate','sps','entropy','policy_loss','value_loss')} for r in trace]))
    for t in [100,400,1200]:
        p=root/'full-17'/f'step{t}.pt'
        if p.exists():add('full-17-s'+str(t),p,f"{labels['full']} · 第 {t} 步",17,t*1024)
    matches=[];notes=[]
    evpath=root/('eval' if (root/'eval'/'summary.json').exists() else 'eval-pilot')/'summary.json'
    if evpath.exists():
        summary=read(evpath)
        for m in summary['matches']:
            if m['model'] in weights:matches.append(dict(m,opponent=names[m['opponent']]))
        if (root/'distinct/summary.json').is_file():
            d=read(root/'distinct/summary.json')
            for m in d['matches']:
                matches.append(dict(m,opponent={'patient':'补测 · 15%','skeptic':'补测 · 69%'}[m['opponent']]))
            notes.append(dict(title='补测真正不同的两种对手',body=f"用全新牌组和 15%、69% 两个阈值复测，看本局全部叫骰与只看最近 1 次叫骰两组的胜率差为 {d['comparisons']['last']['mean'][0]*100:+.2f} 个百分点。按种子依次是 "+'、'.join(f"{v[0]*100:+.2f}" for v in d['comparisons']['last']['per_seed'])+" 个百分点。"))
        data=summary['comparisons']['full_vs_last']
        diff=data['mean_difference'][0]
        notes.append(dict(title='看本局全部叫骰与只看最近 1 次叫骰',body=f"按原登记的 23% 和 69% 两组等权平均，两组胜率相差 {100*diff:+.2f} 个百分点。各训练种子的差值分别为 "+'、'.join(f"{100*x['difference'][0]:+.2f}" for x in data['per_seed'])+" 个百分点。"))
        notes.append(dict(title='如何读表',body="同一批骰局交换座位后重赛。95% 区间按牌局对计算，只反映固定策略的抽样误差。概率型参与过训练。由于五颗骰子可取的概率不连续，23% 与 50% 阈值作出完全相同的决策。"))
    if (root/'response/full-17.json').is_file():
        r=read(root/'response/full-17.json')
        notes.append(dict(title='针对性对手能赢多少',body=f"允许对手事先了解策略，只加叫一次，遇到回叫就开。枚举全部手牌和前几次叫骰后，这样的对手对看本局全部叫骰的 17 号模型可赢 {100*r['mean_win']:.2f}%。这是对手能达到的下界。"))
    if (root/'bluff/full-17/summary.json').exists():
        b=read(root/'bluff/full-17/summary.json')
        d=b['estimates'][1]
        if d['nodes']:
            notes.append(dict(title='冒险叫法是否划算',body=f"看本局全部叫骰的 17 号模型的 {b['args']['games']:,} 局自战中，有 {d['nodes']:,} 次叫骰在被强制开时成立概率低于 25%，且有更稳的选择。模拟原动作与最稳叫法，原动作的最终胜率相差 {d['vs_safe']['delta']*100:+.2f} 个百分点。"))
    notes.append(dict(title='微型游戏的先手优势',body='每人一颗三面骰、一个起叫。无万能时先手均衡胜率为 44.44%，叫 1 取消万能时为 66.67%。这个结论仅适用于微型规则。'))
    response={}
    for m in models:
        i=m['id']
        p=root/'response'/(i+'.npz')
        if not p.exists():continue
        with np.load(p) as r:
            if 'handCodes' not in response:
                response['handCodes']=[''.join(map(str,h)) for h in r['hands']]
            a=np.vstack((r['first_actions'],r['second_actions'])).astype('uint8')
            response[i]=base64.b64encode(a.tobytes()).decode()
    obj=dict(historyLabels=labels,models=models,weights=weights,responses=response,runs=runs,defaultId='full-17',matches=matches,notes=notes,
             hardware='PyTorch PPO · '+' / '.join(sorted(hardware)))
    # Preserve test sets and pair definitions. Examples are frozen gameplay, never live hands.
    sources={'primary':'eval/summary','distinct':'distinct/summary','transfer':'gpu/rule-eval',
             'crowd':'multiplayer/summary','probe':'history_probe/summary'}
    evidence={key:read(root/(p+'.json')) for key,p in sources.items() if (root/(p+'.json')).exists()}
    evidence['responses']={p.stem:read(p) for p in sorted((root/'response').glob('*.json')) if p.stem in response}
    evidence['examples']=[]
    examples=root/'bluff/full-17/games.jsonl'
    if examples.exists():
        with examples.open() as f:
            for line in f:
                row=json.loads(line)
                if row['game'] in (1118,1219):
                    row['hands']=[[i+1 for i,n in enumerate(hand) for _ in range(n)] for hand in row['hands']]
                    evidence['examples'].append(row)
                    if len(evidence['examples'])==2:break
    (web/'archive.js').write_text('window.Archive='+json.dumps(evidence,ensure_ascii=False,allow_nan=False,separators=(',',':'))+';\n')
    data='window.LAB='+json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)+';\n'
    (web/'data.js').write_text(data)
    if (web/'style.css').exists():
        import re
        from mimetypes import guess_type
        source=(web/'index.html').read_text()
        def style(match):
            css=(web/match[1]).read_text()
            def image(m):
                path=web/m[1]
                raw=base64.b64encode(path.read_bytes()).decode('ascii')
                return 'url(data:'+guess_type(str(path))[0]+';base64,'+raw+')'
            css=re.sub(r'url\((room/[-A-Za-z_0-9.]+)\)',image,css)
            return '<style>\n'+css+'\n</style>'
        def script(match):
            return '<script>\n'+(web/match[1]).read_text()+'\n</script>'
        s=re.sub(r'<link rel="stylesheet" href="([-a-z]+\.css)">',style,source)
        s=re.sub(r'<script src="([-a-z]+\.js)"></script>',script,s)
        assert '<script src=' not in s and 'rel="stylesheet"' not in s and 'url(room/' not in s
        Path('DiceLab.html').write_text(s)
    print(len(models),'policies',len(runs),'runs',len(matches),'matchups')

if __name__=='__main__':export()
