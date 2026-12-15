"""Cross-check the browser's local practice cards against the real submission judge.

Run python3 -B scripts/coach_engine_check.py with Node 18+ and the supported
macOS isolation runtime. All research jobs live in a fresh temporary directory.
No web service, cloud connection, credential or existing project is used.
"""
from contextlib import closing
from itertools import combinations_with_replacement
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE / 'research' / 'DiceLab-Research'))
from studio import Study, Participant
from players import get_view
from referee import Game


NODE = r"""
'use strict';
global.window=global;
const assert=require('node:assert/strict');
for (const file of ['data','engine','table-engine','coach-engine']) require('./web/'+file+'.js');
const E=CoachEngine, P=E.presets;
const cases=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const cards=[P.normal,P.steady,P.bold,P.fours,{bid:21,threshold:.37,only:false},
             {bid:60,threshold:0,only:false},{bid:null,threshold:1,only:false}];
assert.equal(E.text(0),'开骰');
assert.equal(E.text(19),'叫 4 个 1');
for(const c of cards) assert.ok(E.describe(c).length>0);
for(const [request,card] of [
  ['我没玩过，教我一局，再帮我想个打法',P.normal],
  ['我想稳一点',P.steady],['我想打得稳一点',P.steady],['看骰子再叫',P.normal],['大胆一点',P.bold],['爱诈',P.bold],['只喊四个1',P.fours],['只叫四个一',P.fours],
  ['优先叫 ４ 个 ３，开骰门槛 37%',cards[4]],['10个6，不行就开',{bid:60,threshold:.5,only:true}],
  ['低于 100% 就开骰',cards[6]],['开骰门槛为 0.5%',{...P.normal,threshold:.005}],
]) assert.deepEqual(E.parse(request),{ok:true,card},request);
assert.deepEqual(E.parse('门槛 50%',P.fours),{ok:true,card:P.normal});
for(const message of ['', '不叫四个一', '稳一点但要读对方暗骰', '4个7','0 个 0','十一颗六','九十个六','2个1',
                      '叫三个5然后四个1', '只喊四个1，开骰门槛50%', '门槛 300%', '<script>1</script>']){
  const r=E.parse(message);
  assert.ok(!r.ok&&r.error,message);
}
for(const bad of [null,{},'4个1',{...P.normal,bid:'13'},{...P.normal,bid:0},{...P.normal,only:true},
                 {...P.normal,bid:'x=1'},{...P.normal,threshold:1.1},{...P.normal,threshold:NaN}]){
  assert.throws(()=>E.python(bad));
}
assert.equal(E.choose(P.fours,[1,1,1,1,1],[18]),19);
assert.equal(E.choose(P.fours,[1,1,1,1,1],[23]),0);
assert.throws(()=>E.choose(P.fours,[1],[17]));
assert.throws(()=>E.choose(P.fours,[1,1,1,1,1],[23,17]));
for(let bid=13;bid<=60;bid++) {
  const c={...P.fours,bid};
  assert.equal(E.choose(c,[6,6,6,6,6],[]),bid);
  assert.equal(E.choose(c,[6,6,6,6,6],[bid]),0);
}
async function main(){
  const progress=[];
  const a=await E.duel(P.fours,'full-29',{onProgress:(done,n)=>progress.push([done,n])});
  assert.deepEqual(progress[0],[0,100]); assert.deepEqual(progress.at(-1),[100,100]);
  assert.deepEqual(a,await E.duel(P.fours,'full-29'));
  const b=await E.duel(P.fours,'probability');
  const c=await E.duel(P.normal,'probability');
  const d=await E.duel(P.fours,P.normal);
  assert.deepEqual(d.rows,b.rows);
  assert.deepEqual([a.wins,a.habit.challenged,b.wins,b.habit.challenged,c.wins],[84,0,9,48,50]);
  const comparison=E.compare(b,c);
  assert.equal(comparison.improved,47); assert.equal(comparison.worsened,6);
  assert.equal(comparison.delta,.41);
  assert.throws(()=>E.compare(a,b));
  assert.throws(()=>E.compare(c,{...c,seed:0}));
  assert.throws(()=>E.compare(b,{...c,rows:c.rows.slice().reverse()}));
  const prng=await E.duel(P.fours,'probability',{games:200,seed:7129});
  assert.deepEqual(prng.rows.slice(0,100),b.rows);
  const swapped=await E.duel(P.normal,P.fours);
  assert.equal(swapped.wins+d.wins,100);
  const aborter=new AbortController();
  await assert.rejects(E.duel(P.normal,'trust',{games:200,signal:aborter.signal,
                      onProgress:n=>{if(n>0)aborter.abort()}}),{name:'AbortError'});
  await assert.rejects(E.duel(P.normal,'full-17',{signal:aborter.signal}),{name:'AbortError'});
  await assert.rejects(E.duel(P.normal,'unknown'));
  for(const opts of [{games:1},{games:99},{games:10002},{seed:-1},{seed:2**32}])
    await assert.rejects(E.duel(P.normal,'full-17',opts));
  const additional=[];
  for(const m of LAB.models.map(m=>m.id).concat(['trust','skeptic'])){
    const test=await E.duel(P.steady,m,{games:10,seed:0});
    assert.equal(test.rows.length,10);
    additional.push(test);
  }
  const strategies=cards.map(card=>({card,src:E.python(card),
    decisions:cases.map(([hand,h])=>E.choose(card,hand,h))}));
  process.stdout.write(JSON.stringify({strategies,results:[a,b,c,d,swapped,...additional],comparison}));
}
main().catch(e=>{console.error(e);process.exitCode=1});
"""


def fixtures():
    rng = random.Random(89641)
    hands = list(combinations_with_replacement(range(1,7),5))
    clues = [[], [13], [14], [17], [18], [19], [20], [60], [15, 19, 24],
             [17, 23, 24], [18, 23, 24], list(range(13,61))]
    cases = [(hand, clues[i % len(clues)]) for i,hand in enumerate(hands)]
    for i in range(13,61):
        for bids in [[i], sorted(rng.sample(range(13,i),min(i-13,6)))+[i]]:
            hand = rng.choice(hands)
            cases.append((hand,bids))
    return cases


def check_matches(payload):
    count = 0
    for result in payload["results"]:
        rows = result['rows']
        assert result['games']==len(rows)
        for i,row in enumerate(rows):
            assert row['seat']==i%2 and row['actions'][-1]==0
            if i%2:
                assert row['hands']==rows[i-1]['hands']
            game=Game(hands=row['hands'])
            for action in row['actions']:
                game.step(action)
            assert game.count==row['count'] and game.rewards.index(1)==row['winner']
            assert row['won']==(row['winner']==row['seat'])
            count+=1
        assert result['firstWins']==sum(r['won'] for r in rows[::2])
        assert result['secondWins']==sum(r['won'] for r in rows[1::2])
        assert result['wins']==result['firstWins']+result['secondWins']
        assert 0<=result['lo']<=result['rate']<=result['hi']<=1
        candidate=[r['actions'][0] for r in rows[1::2]]
        habit=result['habit']
        assert habit['openingCount']==candidate.count(habit['opening'])
        assert habit['challenged']==sum(r['actions'][1]==0 for r in rows[::2])
    before,after=payload['results'][1:3]
    gains=[int(b['won'])-int(a['won']) for a,b in zip(before['rows'],after['rows'])]
    paired=[(a+b)/2 for a,b in zip(gains[::2],gains[1::2])]
    mean=sum(paired)/len(paired)
    half=1.96*math.sqrt(sum((x-mean)**2 for x in paired)/(len(paired)-1)/len(paired))
    c=payload['comparison']
    assert c['delta']==mean and abs(c['lo']-(mean-half))<1e-12 and abs(c['hi']-(mean+half))<1e-12
    print('Browser practice: legal outcomes, matched cards and 95% paired difference verified across',count,'games')


def check_submissions(cases,strategies):
    with tempfile.TemporaryDirectory() as path:
        studio=Study('coach-test',root=Path(path),limit=100)
        for i,item in enumerate(strategies):
            reply=studio.call(f'write-{i}','submit_strategy',dict(code=item['src'],note=f'练习卡 {i+1}'))
            assert reply['mode']=='static' and reply['version']==i+1
            with closing(Participant(str(studio.source(reply['version'])))) as player:
                for (hand,bids),expected in zip(cases,item['decisions']):
                    table=Game(hands=[hand,hand])
                    for a in bids:
                        table.step(a)
                    view=get_view(table,.5)
                    actual=player.decide(view,{}, {})
                    assert expected==actual,(item['card'],hand,bids,expected,actual)
        trial=studio.call('run','run_experiment',dict(version=4,scenario='probability',games=100,batch=1))
        assert trial['status']=='done' and trial['games']==100
        assert studio.call('status','get_budget',{})['used']==100
        print('Studio: %d submissions, %d isolated decisions agree. Separate studio trial completed (%d/100).' %
              (len(strategies), len(strategies)*len(cases), trial['wins']))


def main():
    cases=fixtures()
    proc=subprocess.run(['node','-e',NODE],cwd=HERE,text=True,input=json.dumps(cases),capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr)
    payload=json.loads(proc.stdout)
    check_matches(payload)
    check_submissions(cases,payload['strategies'])


if __name__=='__main__':
    main()
