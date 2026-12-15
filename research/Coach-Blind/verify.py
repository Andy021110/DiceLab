"""Reproduce the draws, opponent moves and scoring independently of web code."""
import csv, gzip, hashlib, json, math, sys
from functools import lru_cache
from pathlib import Path
import numpy as np

base = Path(__file__).resolve().parent
old = ['full-17','full-29','trust','probability','skeptic']
new = ['coach-read','coach-scout','coach-guard','coach-net']
rivals = ['echo','pressure','pivot']
seed = 163381421
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

def shake(*indices):
    text = '/'.join(map(str, (seed, *indices)))
    return hashlib.shake_256(text.encode()).digest(256)

@lru_cache(None)
def deal(i,r,g):
    seat = (shake(i,r)[0]+g)%2
    b = shake(i,r,g)
    dice = [str(1+x%6) for x in b[:60] if x<252]
    return seat, ''.join(sorted(dice[:5])), ''.join(sorted(dice[5:10])), b

@lru_cache(None)
def odds(extra, missing):
    n = 1+extra
    return sum(math.comb(5,k)*n**k*(6-n)**(5-k) for k in range(max(0,missing),6))

def face(a):
    return (a-1)%6+1

@lru_cache(None)
def independent(style, hand, h, bluff):
    wild = 1 not in map(face,h)
    def matches(f):
        bonus = int(wild and f!=1)
        return hand.count(str(f))+bonus*hand.count('1'),bonus
    def gap(a):
        own, extra = matches(face(a))
        return (a+5)//6-own
    def plausible(a):
        return gap(a)<=1+matches(face(a))[1]
    def chance(a):
        return odds(matches(face(a))[1],gap(a))
    last = h[-1] if h else 12
    if last==60:
        return 0
    legal = range(last+1,61)
    if style in ('echo','pressure') and h and not plausible(last):
        return 0
    if style=='echo':
        if h and last+6 in legal and plausible(last+6):
            return last+6
        a = min(legal,key=gap)
        return a if not h or plausible(a) else 0
    if style=='pressure':
        for a in reversed(legal):
            count,bonus=matches(face(a))
            if (a+5)//6==max(count+bonus+1,3)+int(bluff):
                return a
        return 0
    if style!='pivot':
        raise ValueError(style)
    if h and chance(last)<2700+650*(len(h)//2):
        return 0
    own,other = set(map(face,h[-2::-2])),set(map(face,h[-1::-2]))
    value = lambda a: chance(a)+800*((face(a) in other)-2*(face(a) in own))
    a = max(legal,key=value)
    return a if not h or value(a)>=2000 else 0

def check(name,path):
    results = np.empty((3,32,128))
    with gzip.open(path,'rt') as f:
        rows=csv.DictReader(f)
        for n,row in enumerate(rows,1):
            style=row['rival']
            i,r,g = rivals.index(style),int(row['series']),int(row['game'])
            assert 0<=r<32 and 0<=g<128 and (32*i+r)*128+g==n-1
            seat,h0,h1,b=deal(i,r,g)
            assert (seat,h0,h1)==(int(row['seat']),row['dice0'],row['dice1'])
            if name=='coach-scout':
                if g==32:
                    policy=row['expert']
                if g>=32:
                    assert policy==row['expert']
            acts=list(map(int,row['bids_and_open'].split()))
            h=acts[:-1]
            assert 1<=len(h)<=48 and acts[-1]==0 and 13<=h[0]<=h[-1]<=60
            assert all(a<b for a,b in zip(h,h[1:]))
            for step in range(1-seat,len(acts),2):
                bluff=b[63+4*step]<64  # high byte of uint32, probability 1/4
                want=independent(style,(h0,h1)[1-seat],tuple(h[:step]),bluff)
                assert acts[step]==want,(name,n,h,step,want)
            f=face(h[-1])
            actual=(h0+h1).count(str(f))
            if 1 not in map(face,h):
                actual+=(h0+h1).count('1')
            truthful=actual>=(h[-1]+5)//6
            winner=(len(h)-int(truthful))%2
            win=int(winner==seat)
            assert win==int(row['win'])
            results[i,r,g]=win
        assert n==12288
    return results

def ci(x):
    assert x.shape==(32,)
    m=x.mean()
    e=2.039513*x.std(ddof=1)/math.sqrt(32)
    return [round(float(y)*100,6) for y in (m,m-e,m+e)]

def main():
    if not __debug__:
        raise RuntimeError('Do not run with -O')
    seal=base/'freeze.json'
    for name,digest in json.loads(seal.read_text())['hashes'].items():
        assert sha(base/name)==digest,name
    scores,hashes={},{}
    for name in old+new:
        file=base/'runs'/(name+'.csv.gz')
        hashes[name]=sha(file)
        scores[name]=check(name,file)
    scores['baseline']=np.mean([scores[name] for name in old],axis=0)
    scores['new']=np.mean([scores[name] for name in new],axis=0)
    summary={}
    table=[['策略','对手','胜率(%)','95%下界','95%上界','相对旧组差值(百分点)','差值95%下界','差值95%上界']]
    for name,v in scores.items():
        summary[name]={}
        for j,key in enumerate(['all',*rivals]):
            mask=slice(None) if j==0 else slice(j-1,j)
            raw=v[mask].mean((0,2))
            effect=(v-scores['baseline'])[mask].mean((0,2))
            d={'pct':ci(raw),'vs_baseline_pp':ci(effect)}
            if name not in ('baseline','new'):
                d['wins']=int(v[mask].sum())
                d['n']=int(v[mask].size)
            summary[name][key]=d
            table.append([name,key,*d['pct'],*d['vs_baseline_pp']])
    payload=dict(seed=seed,series=32,size=128,trials=110592,old=old,new=new,opponents=rivals,
                 seal=sha(seal),hashes=hashes,rows=summary)
    body=json.dumps(payload,ensure_ascii=False,indent=2)+'\n'
    file=base/'scores.json'
    if file.exists():
        assert json.loads(file.read_text())==payload
    else:
        file.write_text(body)
    with (base/'成绩.csv').open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f).writerows(table)
    print('Verified',payload['trials'],'games',sha(file))
    for name,v in summary.items():
        print(name,*[round(g['pct'][0],2) for g in v.values()],v['all']['vs_baseline_pp'])
    print('New group',summary['new'])

if __name__=='__main__':
    main()
