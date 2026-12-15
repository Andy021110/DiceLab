"""Reconstruct all deals, fixed-opponent moves and outcomes independently in Python 3.9+."""
import csv
import gzip
import hashlib
import io
import itertools
import json
import math
from functools import lru_cache
from pathlib import Path
from statistics import fmean, stdev

ROOT = Path(__file__).resolve().parent
OLD = ['full-17','full-29','trust','probability','skeptic']
V1 = ['coach-read','coach-scout','coach-guard','coach-net']
V2 = ['v2-read','v2-scout','coach-guard','coach-net']
GROUPS = {'baseline':OLD, 'v1':V1, 'v2':V2}
ACTORS = OLD + V1 + V2[:2]
OPP = ['cut','lot','ladder','signal','veil']
SEED, SERIES, SIZE = 992953171,32,128
TRIALS = len(ACTORS)*len(OPP)*SERIES*SIZE
Q = 2.0395134463964077
COLUMNS = 'rival,series,game,seat,dice0,dice1,win,expert,bids_and_open'.split(',')


def sha(path):
    return hashlib.sha256((ROOT/path).read_bytes()).hexdigest()


def shake(*args):
    key = '/'.join(map(str, (SEED,*args)))
    return hashlib.shake_256(key.encode('ascii')).digest(256)


@lru_cache(None)
def deal(i,r,g):
    seat=(shake(i,r)[0]+g)%2
    b=shake(i,r,g)
    dice=[str(1+x%6) for x in b[:60] if x<252]
    return seat,''.join(sorted(dice[:5])),''.join(sorted(dice[5:10])),b


def face(a):
    return str((a-1)%6+1)


def qty(a):
    return (a+5)//6


@lru_cache(None)
def odds(n, gap):
    return sum(math.comb(5,k)*n**k*(6-n)**(5-k) for k in range(max(0,gap),6))


@lru_cache(None)
def reweighted(previous, current):
    # Combinations with multinomial coefficients, independent of the
    # ordered-dice enumeration in JavaScript.
    counts=[0]*6
    for dice in itertools.combinations_with_replacement('123456',5):
        w=math.factorial(5)
        for x in set(dice):
            w//=math.factorial(dice.count(x))
        w*=(1+sum(x in previous for x in dice))**2
        counts[sum(x in current for x in dice)]+=w
    return [sum(counts[n:]) for n in range(6)]


@lru_cache(120000)
def opponent(style,hand,h,draw):
    prev=h[-1] if h else 12
    raises=range(prev+1,61)
    if not raises:
        return 0
    wild=all(face(a)!='1' for a in h)
    def matches(a):
        f=face(a)
        return '1'+f if wild and f!='1' else f
    def need(a):
        return max(0,qty(a)-sum(x in matches(a) for x in hand))
    def score(a):
        return odds(len(matches(a)),need(a))
    if style=='cut':
        if h and score(prev)<3300:
            return 0
        def adjusted(a):
            return (score(a)+2200*(wild and face(a)=='1')+
                    350*(qty(a)-qty(prev+1))) if score(a)>=1000 else 0
        best=max(raises,key=adjusted)
        return 0 if h and adjusted(best)<3000 else best
    if style=='lot':
        if h and score(prev)<900:
            return 0
        weights={0:2*(7776-score(prev)) if h else 0}
        for a in raises:
            weights[a]=max(0,score(a)-1000)
        target=sum(weights.values())*draw
        running=0
        for a,w in weights.items():
            running+=w
            if running*(1<<32)>target:
                return a
        return 0
    if style=='ladder':
        if h:
            base=qty(h[-2]) if len(h)>1 else 2
            if score(prev)<(5500 if qty(prev)-base>=2 else 3100):
                return 0
        for a in raises:
            if score(a)>=(3100 if h else 4800):
                return a
        return 0 if h else max(raises,key=score)
    if style=='signal':
        last=matches(prev) if h else ''
        total=reweighted(last,'1')[0]
        def posterior(a):
            return reweighted(last,matches(a))[need(a)] if need(a)<=5 else 0
        if h and 2*posterior(prev)<total:
            return 0
        best=max(raises,key=lambda a:(posterior(a),a))
        return 0 if h and 100*posterior(best)<53*total else best
    assert style=='veil'
    repeated=len(h)>2 and face(h[-1])==face(h[-3])
    if h and (len(h)>=4 or score(prev)<(1500 if repeated else 2550)):
        return 0
    choices={}
    for a in raises:
        choices.setdefault(face(a),a)
    ranked=sorted(choices.values(),key=lambda a:(-score(a),a))
    if h and score(ranked[0])<1500:
        return 0
    if len(ranked)>1 and score(ranked[1])>=1500 and draw<2**31:
        return ranked[1]
    return ranked[0]


def audit(actor,file):
    counts={name:[0]*SERIES for name in OPP}
    with gzip.open(ROOT/file,'rt',newline='') as f:
        rows=csv.reader(f)
        assert next(rows)==COLUMNS
        n=0
        for n,row in enumerate(rows,1):
            block,g=divmod(n-1,SIZE)
            i,r=divmod(block,SERIES)
            style=OPP[i]
            seat,d0,d1,rand=deal(i,r,g)
            assert row[:6]==[style,str(r),str(g),str(seat),d0,d1],(actor,n)
            assert len(row)==len(COLUMNS)
            policy=int(row[7])
            if actor in ('coach-scout','v2-scout'):
                if g==32:
                    locked=policy
                elif g>32:
                    assert locked==policy,(actor,n,'policy changed')
            actions=tuple(map(int,row[8].split()))
            h=actions[:-1]
            assert 1<=len(h)<=48 and actions[-1]==0
            assert 13<=h[0]<=h[-1]<=60 and all(x<y for x,y in zip(h,h[1:]))
            for k in range(1-seat,len(actions),2):
                u=int.from_bytes(rand[60+4*k:64+4*k],'little') if style in ('lot','veil') else 0
                want=opponent(style,(d0,d1)[1-seat],h[:k],u)
                assert actions[k]==want,(actor,n,k,actions[k],want)
            dice=d0+d1
            total=dice.count(face(h[-1]))
            if all(face(a)!='1' for a in h):
                total+=dice.count('1')
            winner=(len(h)-int(total>=qty(h[-1])))%2
            win=int(seat==winner)
            assert row[6]==str(win),(actor,n)
            counts[style][r]+=win
        assert n==len(OPP)*SERIES*SIZE
    return counts


def interval(x):
    assert len(x)==SERIES
    center=fmean(x)
    half=Q*stdev(x)/math.sqrt(SERIES)
    return [round(100*y,6) for y in (center,center-half,center+half)]


def pairs(a,b):
    return [x-y for x,y in zip(a,b)]


def record(file,body):
    path=ROOT/file
    if path.exists():
        assert path.read_bytes()==body,file
    else:
        with path.open('xb') as f:
            f.write(body)


def main():
    if not __debug__:
        raise RuntimeError('Run without -O')
    freeze=json.loads((ROOT/'freeze.json').read_text())
    for name,digest in freeze['hashes'].items():
        assert sha(name)==digest,name
    assert sha(freeze['update'])==freeze['updateHash']
    manifest=json.loads((ROOT/'runs.json').read_text())
    assert manifest['seal']==sha('freeze.json')
    assert set(manifest['hashes'])=={f'runs/{a}.csv.gz' for a in ACTORS}
    wins={}
    for a in ACTORS:
        path=f'runs/{a}.csv.gz'
        assert sha(path)==manifest['hashes'][path]
        wins[a]=audit(a,path)
    summary={k:{} for k in [*ACTORS,*GROUPS]}
    table=io.StringIO()
    csvout=csv.writer(table)
    csvout.writerow(['策略','对手','胜率(%)','95%下界','95%上界',
                     '相对旧组(百分点)','95%下界','95%上界',
                     '相对一代(百分点)','95%下界','95%上界'])
    for key in ['all',*OPP]:
        subset=OPP if key=='all' else [key]
        n=len(subset)*SIZE
        rates={a:[sum(wins[a][s][r] for s in subset)/n for r in range(SERIES)] for a in ACTORS}
        for name,group in GROUPS.items():
            rates[name]=[fmean(rates[a][r] for a in group) for r in range(SERIES)]
        for name,x in rates.items():
            row={'pct':interval(x),'vs_baseline_pp':interval(pairs(x,rates['baseline'])),
                 'vs_v1_pp':interval(pairs(x,rates['v1']))}
            if name in ACTORS:
                row.update(wins=sum(sum(wins[name][s]) for s in subset),n=SERIES*n)
            summary[name][key]=row
            csvout.writerow([name,key,*row['pct'],*row['vs_baseline_pp'],*row['vs_v1_pp']])
    result={'seed':SEED,'series':SERIES,'size':SIZE,'trials':TRIALS,'groups':GROUPS,
            'opponents':OPP,'seal':sha('freeze.json'),'runManifest':sha('runs.json'),
            'rows':summary,'wins_by_series':wins}
    record('scores.json',(json.dumps(result,indent=2,ensure_ascii=False)+'\n').encode())
    record('成绩.csv',table.getvalue().encode('utf-8-sig'))
    print('Verified',TRIALS,'games. SHA-256:',sha('scores.json'))
    for key in summary:
        print(key,summary[key]['all'])


if __name__=='__main__':
    main()
