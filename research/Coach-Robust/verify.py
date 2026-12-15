"""Offline probability, action, compression and paired replay checks."""
import sys,random,json,hashlib,base64,subprocess
from robust import TABLE, BINS, POLICY, HAND_ID,TYPES,choose,probs,policy
from audit import HERE,ROOT,FACES,PRIOR,raw,BOTS,HANDS
from response import solve
from dicelab.game import Game,Rules,heuristic
import numpy as np
from exact import pay

def check():
    assert hashlib.sha256(base64.b64decode(POLICY['data'])).hexdigest()==POLICY['sha256']
    rules=Rules();bindigest=hashlib.sha256();expected=bytearray()
    for w in (0,1):
        for last in [0,*range(13,61)]:
            if w and last%6==1 or not w and last==0:continue
            h=() if not last else (last,) if w or last%6==1 else (13,last)
            assert w==rules.wild(h)
            mask=np.ones(61,bool);mask[list(rules.legal(h))]=False
            assert not policy(last,w)[:,mask].any()
            assert np.all(BINS[w,last].sum(1)==65535)
            for i,hand in enumerate(TYPES):
                dist=np.array(probs(hand[::-1],h))
                bindigest.update(np.round(65535*dist).astype('<u2').tobytes())
                for unit in (0,.5,.999999,((i*13+last*59)%1009)/1009):
                    expected.append(choose(hand,h,unit))
                for name,t in [('trust',.15),('normal',.5),('skeptic',.69)]:
                    a=heuristic((hand,len(h)%2,h,w,rules.legal(h)),rules,t)
                    assert BOTS[name][w,last,i]==a
    js=r"""
    global.window={};require('./robust.js');
    const m=window.RobustCoach,crypto=require('crypto'),hash=()=>crypto.createHash('sha256');
    const hb=hash(),ha=hash(),hands=[];
    for(let a=1;a<=6;a++)for(let b=a;b<=6;b++)for(let c=b;c<=6;c++)for(let d=c;d<=6;d++)for(let e=d;e<=6;e++)
       hands.push([e,b,d,a,c]);
    for(const w of [0,1])for(let l=0;l<=60;l++){
      if((l&&l<13)||(!w&&!l)||(w&&l%6===1))continue;
      const h=!l?[]:w||l%6===1?[l]:[13,l];
      for(let i=0;i<252;i++){
        const row=m.probs(hands[i],h);
        const bytes=Buffer.alloc(122);
        row.forEach((p,a)=>bytes.writeUInt16LE(Math.round(65535*p),2*a)); hb.update(bytes);
        ha.update(Buffer.from([0,.5,.999999,((i*13+l*59)%1009)/1009].map(u=>m.choose(hands[i],h,u))));
      }
    }
    console.log(hb.digest('hex'),ha.digest('hex'));
    """
    d=subprocess.check_output(['node','-e',js],text=True,cwd=HERE).split()
    assert d==[bindigest.hexdigest(),hashlib.sha256(expected).hexdigest()]
    print('22,428 private information states; 89,712 samples agree in JS and Python.')
    report=json.loads((HERE/'exact.json').read_text())
    assert report['id']==POLICY['sha256']
    for name in BOTS:
        rates=pay(TABLE,BOTS[name])
        for k,v in rates.items():assert abs(v-report['rates'][name][k])<1e-10
    atk=solve(TABLE)
    assert np.isclose(atk['attack'],report['one_raise_attack']['attack'],rtol=0,atol=1e-11)
    a,b=solve(TABLE,True)
    rng=random.Random(483931)
    by=[]
    for seat in (0,1):
        wins=0
        for k in range(20000):
            g=Game(rng=rng)
            while g.rewards is None:
                hand,s,h,_,allowed=g.observe()
                if s==seat:
                    hid=HAND_ID[tuple(sorted(hand))]
                    action=a[hid] if not h else b[h[0]-13,hid] if len(h)==1 else 0
                else:
                    action=choose(hand,h,rng.random())
                g.step(int(action))
            wins+=int(g.rewards[seat]>0)
        by.append(wins/20000)
    assert np.allclose(by,[atk['attack_first'],atk['attack_second']],rtol=0,atol=.015)
    print('Independent scalar replay: one-raise attacker, seed 483931, 20k per seat',by)
    print('Exact fixed-opponent checks passed.')
if __name__=='__main__':check()
