"""Resummarize the paired development series. No effect on the frozen selector."""
from pathlib import Path
import csv,json,numpy as np
D=Path(__file__).resolve().parent
stats=json.loads((D/'development.json').read_text())
assert len(stats['rows'])==18
groups={'旧版最初五位':['full-17','full-29','trust','probability','skeptic'],
    '复测转开发':['echo','pivot','pressure'],'专项抢高':['pressure'],
    '中途换招':['shift'],'先伪装再改叫':['mask'],'对手也调整':['learning'],
    '额外对手':['full-43','two-43','two-29','last-17','last-29','varied','fours'],
    '18项等权':list(stats['rows'])}
rows=[]
for role in ['coach-read','coach-scout']:
    for suffix,num,index in [('全128局',128,0),('后96局',96,1)]:
        for name,keys in groups.items():
            p=np.array([[stats['rows'][k][role+'-'+version]['totals'] for k in keys] for version in ('v1','v2')])[...,index]/num
            assert p.shape==(2,len(keys),32)
            before,after=p.mean(axis=(1,2));delta=p[1]-p[0]
            margin=1.96*np.sqrt(delta.var(axis=1,ddof=1).sum()/32)/len(keys)
            values=[round(100*v,4) for v in (before,after,after-before,after-before-margin,after-before+margin)]
            rows.append([role,suffix,name,*values])
            if (role=='coach-read')==(index==0):print(role,name,*values)
with (D/'开发复测.csv').open('w',encoding='utf-8-sig') as f:
    w=csv.writer(f)
    w.writerow(['角色','范围','组别','一代胜率(%)','二代胜率(%)','差值(百分点)','差值区间下界','差值区间上界'])
    w.writerows(rows)
