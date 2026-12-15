"""Construct the research page strictly from the archived experimental outputs."""
import json, csv
from pathlib import Path
from .evaluate import HISTORY, SEEDS
def read(p):
    return json.loads(p.read_text())
def main(root=Path('results')):
    d=dict(trainGames=0,cpuGames=0,gpuGames=0,transfers=[],history=[],responses=[],bluff=[],gpu=[],gpuBench=[],micro=[])
    case_path=root/'bluff/full-17'
    if case_path.exists():
        with (case_path/'bids.csv').open() as f:row=next(x for x in csv.DictReader(f) if x['game']=='1' and x['turn']=='0')
        game=json.loads((case_path/'games.jsonl').read_text().splitlines()[1])
        assert game['game']==1 and game['bids'][0]==17
        d['case']=dict(hand=[k+1 for k,v in enumerate(game['hands'][0]) for _ in range(v)],called=int(row['bid']),safe=int(row['safe_bid']),
                       probability=float(row['p']),safeProbability=float(row['p_safe']),won=game['winner']==0)
        d['bluffGames']=read(case_path/'summary.json')['args']['games']
    d.update(transferN=30000,gpuTrain=3072000,gpuPairs=10000)
    names={'patient':'信任型 15%','prob':'概率型 50%','skeptic':'怀疑型 69%','full-17':'原对手 · 17','full-29':'全历史 · 29','full-43':'全历史 · 43'}
    groups={'last':'仅上一口','two':'最近两口','full':'全历史'}
    def games(path):
        if not (path/'final.pt').is_file():return 0
        trace=(path/'trace.jsonl').read_text().splitlines()
        last=json.loads(trace[-1])
        assert last['step']==len(trace)==3000
        return last['episodes']
    if (root/'transfer/summary.json').is_file():
        transfer=read(root/'transfer/summary.json')
        assert transfer['n']==30000
        d['transfers']=[dict(r,rival=names[r['rival']]) for r in transfer['results']]
    if (root/'distinct/summary.json').is_file():
        s=read(root/'distinct/summary.json')
        for i,k in enumerate(s['seeds']):
            vals={h:s['models'][f'{h}-{k}'] for h in HISTORY}
            d['history'].append(dict(seed=k,**vals,diff=s['comparisons']['last']['per_seed'][i]))
    for seed in SEEDS:
        for h in HISTORY:
            model=f'{h}-{seed}'
            d['cpuGames']+=games(root/model)
            p=root/'response'/(model+'.json')
            if p.exists():
                r=read(p)
                d['responses'].append(dict(model=f'{groups[h]} · {seed}',first=r['responder_first'],second=r['responder_second'],mean=r['mean_win']))
        p=root/f'bluff/full-{seed}/summary.json'
        if p.exists():
            est=read(p)['estimates'][1]
            if est['nodes']:
                d['bluff'].append(dict(seed=seed,nodes=est['nodes'],delta=[est['vs_safe']['delta'],*est['vs_safe']['ci95']]))
    g=root/'gpu'
    for name in ('always-17','none-17','full-17'):d['gpuGames']+=games(g/name)
    d['trainGames']=d['gpuGames']+d['cpuGames']
    if (g/'rule-eval.json').exists():
        data=read(g/'rule-eval.json')['rows']
        for mode,label in [('none','无万能'),('always','始终万能'),('cancel','叫 1 后取消')]:
            rows={r['rival']:r for r in data if r['mode']==r['train']==mode}
            if rows:
                d['gpu'].append(dict(name=label,turns=rows['prob']['turns'],**{k:r['win'][0] for k,r in rows.items()}))
    if (g/'trigger.json').exists():
        ti=read(g/'trigger.json')
        d['triggerN']=ti['trials_per_policy_per_mode']
        for r in ti['result']:
            label={'always':'始终万能','none':'无万能','cancel':'叫 1 后取消'}[r['trained_mode']]
            for row in d['gpu']:
                if row['name']==label:
                    row.update(trigger=r['triggered'],flip=r['winner_changed'])
    for b in [256,1024,4096]:
        p=g/f'bench/cuda-{b}/performance.json'
        if p.exists():
            d['gpuBench'].append(dict(batch=b,cpu=round(read(root/f'bench/cpu-{b}/performance.json')['throughput']),gpu=round(read(p)['throughput'])))
    for f in [3,4]:
        rows=read(root/'micro/summary.json')['runs']
        d['micro'].append(dict(faces=f,**{r['mode']:r['lp_first_win'] for r in rows if r['faces']==f}))
    (root/'report.json').write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False))
    template=Path('web/report.template.html')
    if template.exists():
        s=template.read_text()
        assert '__REPORT_DATA__' in s
        Path('研究报告.html').write_text(s.replace('__REPORT_DATA__',json.dumps(d,ensure_ascii=False,allow_nan=False)))
    print('archived training games',d['trainGames'])
if __name__=='__main__':main()
