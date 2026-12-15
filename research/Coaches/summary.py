"""Independent scoring of every action tape; each repetition is a paired block."""
import csv, gzip, json, math, hashlib, sys
from pathlib import Path
import numpy as np
base=Path(__file__).resolve().parent
root=base.parents[1]
old=['full-17','full-29','trust','probability','skeptic']
selected=['coach-read','coach-scout','coach-guard','coach-net']
names=old+selected
groups=[list(range(5)),[5,6,7],[8],[9],[10]]
labels=['熟悉固定','陌生固定','中途换招','伪装对手','双方调整']
sources=old+['full-43','two-43','varied','shift','mask','learning']
def stats(sample):
    assert sample.shape==(32,)
    mean=sample.mean()
    margin=2.040*sample.std(ddof=1)/math.sqrt(len(sample))
    return [round(float(v)*100,5) for v in [mean,mean-margin,mean+margin]]
def pack(rec):
    # Diagnostic detail never reweights the equal group mean.
    means=np.array([rec[ix].mean((0,2)) for ix in groups])
    return np.vstack((means.mean(0),means))
def summarize(ids,revision=False):
    records={};stock={};trace={};hashes={};example={}
    for name in ids:
        saved=name.replace('coach-','v2-') if revision and name in selected[:2] else name
        tape=base/'runs'/(saved+'.csv.gz')
        hashes[name]=hashlib.sha256(tape.read_bytes()).hexdigest()
        scores=np.zeros((11,32,128))
        plan=np.zeros_like(scores,dtype=int)
        with gzip.open(tape,'rt') as f:
            header=json.loads(f.readline())
            assert header['id']==saved and header['seed']==5319187 and header['fixtures']==sources
            n=0
            for row in csv.reader(f):
                g,r,j,seat=map(int,row[:4]);h0,h1=row[4:6];win,pi=map(int,row[6:8]);op=row[8];acts=list(map(int,row[9:]))
                assert (g*32+r)*128+j==n and 0<=r<32 and 0<=j<128 and len(h0)==len(h1)==5
                assert set(h0+h1)<=set('123456') and seat in (0,1) and (j==0 or seat!=last_seat)
                last_seat=seat
                assert stock.setdefault(n,(h0,h1,seat))==(h0,h1,seat)
                assert len(acts)>=2 and acts[-1]==0 and 13<=acts[0]<=acts[-2]<=60
                assert all(a<b for a,b in zip(acts[:-2],acts[1:-1]))
                q,face=divmod(acts[-2]-1,6)
                dice=h0+h1
                matches=dice.count(str(face+1))+(dice.count('1') if all(a%6!=1 for a in acts[:-1]) else 0)
                bidder=(len(acts)-2)%2
                winner=bidder if matches>q else 1-bidder
                assert int(seat==winner)==win
                if g==8:assert op==('full-17' if j<64 else 'probability')
                if g==9:assert op==('probability' if j<32 else 'fours')
                if g<8:assert op==sources[g]
                scores[g,r,j]=win;plan[g,r,j]=pi
                # First hand of the first series, selected solely by its fixed index.
                if n==0:example[name]=dict(seat=seat,hands=[h0,h1],actions=acts,count=matches,win=win)
                n+=1
            assert n==11*32*128
        if name=='coach-scout':assert (plan[:,:,32:]==plan[:,:,32:33]).all()
        if name in ('coach-read','coach-scout') and not revision:
            lags=[]
            for p in plan[8,:,64:]:
                target=np.isin(p,[4,5,8])
                lags.append(next((j+3 for j in range(62) if all(target[j:j+3])),65))
            trace[name]={'median':float(np.median(lags)),'missed':lags.count(65),'lags':lags}
        records[name]=scores
    records['baseline']=np.mean([records[n] for n in old],0)
    records['new']=np.mean([records[n] for n in selected if n in ids],0)
    rows={}
    for k,rec in records.items():
        d={}
        for phase,start in [('all',0),('locked',32)]:
            allmean=pack(rec[:,:,start:])
            diff=allmean-pack(records['baseline'][:,:,start:])
            d[phase]=dict(groups=[stats(v) for v in allmean],effect=[stats(v) for v in diff])
        d['samples']=[stats(x.mean(axis=1)) for x in rec]
        d['shift']=[stats(x.mean(axis=1)) for x in np.split(rec[8],8,axis=1)]
        d['mask']=[stats(x.mean(axis=1)) for x in np.split(rec[9],8,axis=1)]
        d['wins']=float(rec.sum())
        rows[k]=d
    # Post-hoc, descriptive paired contrasts. Do not select a winner on these.
    compare={}
    for a,b in [('coach-net','coach-read'),('new','trust'),('new','full-17')]:
        if a in records and b in records:
            compare[a+' vs '+b]=[stats(x) for x in pack(records[a]-records[b])]
    data=dict(seed=5319187,size=128,series=32,labels=labels,fixtures=sources,
              trials=len(ids)*11*32*128,rows=rows,response=trace,hashes=hashes,sample=example,compare=compare)
    for k,v in rows.items():
        print(k,[round(x[0],2) for x in v['all']['groups']], 'difference',v['all']['effect'][0], 'post32',v['locked']['groups'][0][0])
    for k,r in trace.items():print(k,'median/failed',r['median'],r['missed'])
    print('NEW / OLD all',rows['new']['all']['groups'][0][0]/rows['baseline']['all']['groups'][0][0])
    return data
if __name__=='__main__':
    if '--partial' in sys.argv:
        summarize([n for n in names if (base/'runs'/(n+'.csv.gz')).exists()])
    else:
        d=summarize(names)
        val=json.loads((root/'research/Coach-T4/evaluation.json').read_text())
        assert val['model_hashes']['gpu']==hashlib.sha256((root/'research/Coach-T4/gpu/final.pt').read_bytes()).hexdigest()
        assert d['sample']['coach-read']['actions']==[17,30,36,0] and d['sample']['coach-net']['actions']==[17,24,36,42,0]
        d['validation']=dict(stress=val['results']['gpu']['groups']['stress']['mean'],
                             other=val['results']['gpu']['groups']['other']['mean'],
                             old=val['results']['full-17']['groups']['other']['mean'],
                             other_models=val['groups']['other'],pairs=val['pairs'],seed=val['seed'])
        (base/'scores.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
        with (base/'成绩.csv').open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f)
            w.writerow(['策略','计分','环境','胜率(%)','下界','上界','与原陪练平均差(百分点)','差值下界','差值上界'])
            for k,v in d['rows'].items():
                for phase,tag in [('all','全部128局'),('locked','后96局')]:
                    for i,group in enumerate(['五组等权']+labels):
                        w.writerow([k,tag,group,*v[phase]['groups'][i],*v[phase]['effect'][i]])
