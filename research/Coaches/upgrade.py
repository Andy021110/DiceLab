"""Score new selectors on already disclosed panels, then publish alongside first results."""
import csv, json, sys, hashlib
import numpy as np
import summary as first
from summary import root, base
sys.path.insert(0,str(root/'research/Coach-Blind'))
import verify as blind

def dev():
    data=json.loads((base/'scores.json').read_text())
    previous=json.loads((blind.base/'scores.json').read_text())
    new=first.summarize(first.names,revision=True)
    new['labels'][1]='其他固定'
    assert new['sample']['coach-read']['actions']==[17,18,24,30,36,42,0]
    assert new['sample']['coach-read']['count']==7 and new['sample']['coach-read']['win']==1
    assert (root/'web/transfer.js').read_bytes()==(root/'research/Coach-Transfer/transfer.js').read_bytes()
    for k in first.names:
        if k not in first.selected[:2]:
            assert data['hashes'][k]==new['hashes'][k]
    sha=blind.sha
    ret={}
    for name in first.names:
        replay=blind.base/'runs'/(name+'.csv.gz')
        if name in first.selected[:2]:replay=base/'runs'/('retest-'+name.split('-')[1]+'.csv.gz')
        else:assert previous['hashes'][name]==sha(replay)
        ret[name]=blind.check(name,replay)
    ret['new']=np.mean([ret[k] for k in first.selected],axis=0)
    ret['baseline']=np.mean([ret[k] for k in first.old],axis=0)
    ret['v1']=np.mean([blind.check(k,blind.base/'runs'/(k+'.csv.gz')) for k in first.selected],axis=0)
    check={}
    for k,d in ret.items():
        checks={}
        for j,g in enumerate(['all']+blind.rivals):
            mask=slice(None) if j==0 else slice(j-1,j)
            checks[g]=dict(pct=blind.ci(d[mask].mean((0,2))),
                           vs_baseline_pp=blind.ci((d-ret['baseline'])[mask].mean((0,2))),
                           vs_first_pp=blind.ci((d-ret['v1'])[mask].mean((0,2))))
        check[k]=checks
        print(k,[round(y['pct'][0],2) for y in checks.values()])
    assert check['v1']['all']['pct']==previous['rows']['new']['all']['pct']
    passed=(new['rows']['new']['all']['groups'][0][0]>=data['rows']['new']['all']['groups'][0][0]-2 and
            check['new']['all']['pct'][0]>check['v1']['all']['pct'][0])
    decision=dict(transfer_sha=sha(root/'research/Coach-Transfer/transfer.js'),deploy_v2=passed,
                  round1_main=data['rows']['new']['all']['groups'][0][0],round2_main=new['rows']['new']['all']['groups'][0][0],
                  round1_retest=check['v1']['all']['pct'][0],round2_retest=check['new']['all']['pct'][0],
                  plan_sha=sha(base/'revision.md'))
    print(decision)
    archive=base/'release.json'
    if archive.exists():assert json.loads(archive.read_text())==decision
    else:archive.write_text(json.dumps(decision,indent=2)+'\n')
    (base/'scores-v2.json').write_text(json.dumps(dict(main=new,retest=check),ensure_ascii=False,indent=2)+'\n')
    with (base/'二代成绩.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f)
        w.writerow(['策略','计分','环境','胜率(%)','下界','上界','与原陪练平均差(百分点)','差值下界','差值上界'])
        for k,v in new['rows'].items():
            for phase,tag in [('all','全部128局'),('locked','后96局')]:
                for i,group in enumerate(['五组等权']+new['labels']):
                    w.writerow([k,tag,group,*v[phase]['groups'][i],*v[phase]['effect'][i]])
        for k,v in check.items():
            for g,p in zip(['三者平均','跟点','抢高','换点'],v.values()):
                w.writerow([k,'原题复测',g,*p['pct'],*p['vs_baseline_pp']])
    d=dict(new if passed else data)
    d.update(validation=data['validation'],first=data,blind=previous,retest=check,release=decision)
    return d

if __name__=='__main__':
    assert __debug__
    d=dev()
    if '--publish' in sys.argv:
        d['holdout']=json.loads((root/'research/Coach-Holdout/scores.json').read_text())
        assert d['holdout']['trials']==225280 and d['release']['deploy_v2']
        assert d['holdout']['opponents']==['cut','lot','ladder','signal','veil']
        assert d['holdout']['seal']==blind.sha(root/'research/Coach-Holdout/freeze.json')
        (root/'web/coach-scores.js').write_text('window.CoachScores='+json.dumps(d,ensure_ascii=False,separators=(',',':'))+';\n')

