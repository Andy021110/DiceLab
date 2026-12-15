"""Independent, parameterized reference referee. Seats are ordered from the opener."""
from dataclasses import dataclass
from collections import Counter
from functools import lru_cache
import math, random

@dataclass(frozen=True)
class Rules:
    players:int=2
    dice:int=5
    faces:int=6
    min_bid:int=3
    mode:str='cancel'
    def __post_init__(self):
        if self.players<2 or self.dice<1 or self.faces<2 or not 1<=self.min_bid<=self.players*self.dice:
            raise ValueError('inconsistent table size')
        if self.mode not in ('none','always','cancel'):
            raise ValueError('unknown wild mode')
    def decode(self,a):
        return (a-1)//self.faces+1,(a-1)%self.faces+1
    def wild(self,h):
        return self.mode=='always' or self.mode=='cancel' and all(self.decode(a)[1]!=1 for a in h)
    def legal(self,h):
        return ((0,) if h else ())+tuple(range(h[-1]+1 if h else (self.min_bid-1)*self.faces+1,
                                                   self.players*self.dice*self.faces+1))

class Game:
    def __init__(self,rules=Rules(),hands=None,rng=None):
        self.rules=rules
        rng=rng or random.Random()
        if hands is None:
            hands=[[rng.randint(1,rules.faces) for _ in range(rules.dice)] for _ in range(rules.players)]
        self.hands=tuple(tuple(h) for h in hands)
        if (len(self.hands)!=rules.players or any(len(h)!=rules.dice or
                any(f<1 or f>rules.faces for f in h) for h in self.hands)):
            raise ValueError('invalid dice')
        self.history=()
        self.rewards=None
        self.count=None
    @property
    def seat(self):
        return len(self.history)%self.rules.players
    def observe(self):
        if self.rewards is not None:
            raise RuntimeError('already settled')
        r=self.rules
        return (self.hands[self.seat],self.seat,self.history,r.wild(self.history),r.legal(self.history))
    def step(self,action):
        if self.rewards is not None or action not in self.rules.legal(self.history):
            raise ValueError('action unavailable')
        if action:
            self.history+=(action,)
            return
        r=self.rules
        n,f=r.decode(self.history[-1])
        wild=r.wild(self.history)
        self.count=sum(v==f or (v==1 and wild) for hand in self.hands for v in hand)
        caller=self.seat
        bidder=(caller-1)%r.players
        self.rewards=[0]*r.players
        self.rewards[bidder]=1 if self.count>=n else -1
        self.rewards[caller]=-self.rewards[bidder]
        return self.rewards

@lru_cache(None)
def chance(total,required,faces,matches):
    if required<=0: return 1.
    p=matches/faces
    return sum(math.comb(total,k)*p**k*(1-p)**(total-k) for k in range(required,total+1))

def heuristic(obs,rules,threshold=.5):
    hand,seat,h,wild,legal=obs
    c=Counter(hand)
    def probability(a):
        n,f=rules.decode(a)
        special=wild and f!=1
        return chance((rules.players-1)*rules.dice,n-c[f]-special*c[1],rules.faces,1+int(special))
    if h and (len(legal)==1 or probability(h[-1])<threshold):return 0
    return max((a for a in legal if a),key=probability)
