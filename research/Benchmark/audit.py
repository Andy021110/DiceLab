"""Verify schedules, grouped estimates and optional full trajectories. Python standard library."""
import hashlib,json,sys,math
from pathlib import Path
from statistics import mean,stdev
D=Path(__file__).resolve().parent
read=lambda f:json.loads((D/f).read_bytes())
assert __debug__
s=read('results.json')
r=read('series.json')
c=read('protocol.json')
assert c==r['config']==s['config']
sha=lambda data:hashlib.sha256(data).hexdigest()
for path,digest in r['digests'].items():
    assert sha((D.parents[1]/path).read_bytes())==digest,path
assert sha((D/'series.json').read_bytes())==s['tapesSHA256']
tapes=r['tapes']
assert len(tapes)==len(s['entries'])==18 and len(s['groups'])==6
assert len({v[0] for rows in tapes.values() for v in rows})==c['series']*18
mask=2**32-1
def mix(a):
    a&=mask
    a=((a^(a>>16))*0x7feb352d)&mask
    a=((a^(a>>15))*0x846ca68b)&mask
    return a^(a>>16)
def seed(*args):
    return int(sha('/'.join(str(x) for x in (c['seed'],*args)).encode())[:8],16)
for gi,group in s['groups'].items():
    assert len(group['ids'])==3
    for j in range(c['series']):
        members=group['ids'][:]
        if gi=='C':
            v=seed('shuffle',j)
            for k in (2,1):
                v+=0x9e3779b9
                sel=(mix(v)*(k+1))>>32
                members[k],members[sel]=members[sel],members[k]
        for slot,op in enumerate(members):
            start,bits,d=tapes[op][j]
            assert start==seed('public',gi,j,slot)
            assert len(bits)==64 and min(bits)>='0' and max(bits)<=('7' if gi in 'AC' else '3')
            assert len(bytes.fromhex(d))==32
# Audit the archived schedule without redrawing after seeing scores.
by_group={}
for g,group in s['groups'].items():
    seeds={mix(x[0]+(i+1)*0x85ebca6b) for k in group['ids'] for x in tapes[k] for i in range(64)}
    assert len(seeds)==3*c['series']*64
    by_group[g]=seeds
overlap={(a,b):len(x&y) for a,x in by_group.items() for b,y in by_group.items() if a<b and x&y}
print('Repeated draw seeds between groups:',overlap)
def check(x,y):
    assert abs(x-y)<=.000051,(x,y)
def estimate(x):
    m=mean(x)
    h=1.96*stdev(x)/math.sqrt(len(x))
    return (m,m-h,m+h)
def verify(obj,ids,g):
    oracle=g in c['oracleGroups']
    assert len(obj['windows'])==9 and len(obj['cumulative'])==9
    assert [obj['focus'][k] for k in ('a','b')]==c['focus'][g]
    for item in [obj['all'],obj['first'],obj['last'],obj['focus'],*obj['halves'],*obj['windows']]:
        a,b=item['a'],item['b']
        assert item['games']==(b-a+1)*len(ids)*c['series']
        v=[]
        for series in range(c['series']):
            text=''.join(tapes[id][series][1][a-1:b] for id in ids)
            values=[sum(bool(int(ch)&bit) for ch in text)*100/len(text) for bit in [1,2,4]]
            v.append(values)
        check(item['old'],mean(x for x,y,z in v))
        check(item['current'],mean(y for x,y,z in v))
        for x,y in zip(item['delta'],estimate([y-x for x,y,z in v])):check(x,y)
        assert ('oracle' in item)==('gap' in item)==oracle
        if oracle:
            check(item['oracle'],mean(z for x,y,z in v))
            for x,y in zip(item['gap'],estimate([z-y for x,y,z in v])):check(x,y)
    for item in obj['cumulative']:
        b=item['b']
        text=''.join(row[1][:b] for id in ids for row in tapes[id])
        rates=[sum(bool(int(ch)&bit) for ch in text)*100/len(text) for bit in [1,2,4]]
        check(item['old'],rates[0]);check(item['current'],rates[1])
        if oracle:
            assert abs(item['loss']-(rates[2]-rates[1])*b/100)<.00013
            assert abs(item['oldLoss']-(rates[2]-rates[0])*b/100)<.00013
for group,obj in s['groups'].items():
    verify(obj,obj['ids'],group)
    for id in obj['ids']:verify(s['entries'][id],[id],group)
print('Verified public protocol, seeds, summaries, intervals and cumulative curves.')
if len(sys.argv)==1:sys.exit()
def dice(series,j):
    v=mix(series+(j+1)*0x85ebca6b)
    while True:
        v+=0x9e3779b9
        x=mix(v)
        if x<4294967292:yield x%6+1
def settle(hand,h):
    assert h and all(type(x)==int and 12<x<=60 for x in h)
    assert h==sorted(set(h))
    face=1+(h[-1]-1)%6
    wild=not any(x%6==1 for x in h)
    count=sum(x==face or (wild and x==1) for row in hand for x in row)
    return (len(h)-int(count>=(h[-1]+5)//6))%2
visited=set()
total=0
with open(sys.argv[1]) as f:
    for line in f:
        id,i,start,history=json.loads(line)
        assert (id,i) not in visited
        visited.add((id,i))
        v,bits,digest=tapes[id][i]
        assert start==v and len(history)==64
        assert sha(json.dumps(history,separators=(',',':')).encode())==digest
        for j,(seat,hands,old,new,ref) in enumerate(history):
            rolls=dice(start,j)
            assert seat==((mix(start^0x341ce9ef)+j)%2)
            assert hands==[sorted(next(rolls) for _ in range(5)) for _ in range(2)]
            plays=[old,new]
            if id[0] in 'ac':plays.append(ref)
            else:assert ref is None
            flags=sum((1<<k) for k,h in enumerate(plays) if settle(hands,h)==seat)
            assert flags==int(bits[j])
            total+=len(plays)
assert len(visited)==len(tapes)*c['series']
assert total==s['evaluatedGames']+s['referenceGames']
print('Independent referee verified',total,'outcomes including reference plays.')

