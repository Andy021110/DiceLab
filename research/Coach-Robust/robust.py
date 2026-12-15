"""Offline two-player robust coach. The runtime never receives an opponent hand."""
from base64 import b64decode
from itertools import combinations_with_replacement
import numbers,json
from pathlib import Path
import numpy as np

POLICY=json.loads(Path(__file__).with_name('robust.json').read_text())
assert POLICY['schema']=='dice.robust.1'
TYPES=list(combinations_with_replacement(range(1,7),5))
HAND_ID={h:i for i,h in enumerate(TYPES)}

def unpack(encoded):
    buf=memoryview(b64decode(encoded,validate=True))
    bins=np.zeros((2,61,252,61),dtype=np.uint16)
    i=0
    for w in (0,1):
        for last in (0,*range(13,61)):
            if w and last%6==1 or not w and last==0:
                continue
            for row in bins[w,last]:
                size=buf[i];i+=1
                left=65535
                for k in range(size):
                    a=buf[i];i+=1
                    mass=left
                    if k<size-1:
                        mass=buf[i]+256*buf[i+1];i+=2
                    if not ((a==0 and last) or 13<=a<=60 and last<a):raise ValueError('illegal action')
                    if row[a]!=0 or not 0<mass<=left:raise ValueError('invalid mass')
                    row[a]=mass
                    left-=mass
                if left:raise ValueError('invalid row')
    if i!=len(buf):raise ValueError('extra data')
    return bins

BINS=unpack(POLICY['data'])
TABLE=BINS.astype(float)/65535.0
BINS.flags.writeable=TABLE.flags.writeable=False

def policy(last_bid,wild):
    """252 x 61. Opening is (0, True); hands in dicelab.bluff.HANDS order."""
    if not isinstance(last_bid,numbers.Integral) or (last_bid!=0 and not 13<=last_bid<=60):
        raise ValueError('bad bid')
    if wild not in (0,1) or (wild and last_bid%6==1) or (not wild and not last_bid):
        raise ValueError('bad wild flag')
    return TABLE[int(wild),last_bid]

def row(hand,history):
    if len(hand)!=5 or any(not isinstance(v,numbers.Integral) or not 1<=v<=6 for v in hand):raise ValueError('bad hand')
    last=0; wild=1
    for a in history:
        if not isinstance(a,numbers.Integral) or not 13<=a<=60 or a<=last:raise ValueError('bad history')
        if a%6==1:wild=0
        last=int(a)
    return wild,last,HAND_ID[tuple(sorted(hand))]

def probs(hand,history):
    return TABLE[row(hand,history)].tolist()

def choose(hand,history,unit):
    if not 0<=unit<1:raise ValueError('unit must be in [0,1)')
    weights=BINS[row(hand,history)]
    mass=0;u=unit*65535
    for a in weights.nonzero()[0]:
        mass+=int(weights[a])
        if u<mass:return int(a)
    raise AssertionError('invalid cumulative mass')
