// node verify.cjs, no network or browser required.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
global.window=global;
require('../../../web/table-engine.js');
require('./ef.js');
const T=DiceTable,roles=BenchEF,clone=x=>JSON.parse(JSON.stringify(x));
const meta=require('../../Ceiling/prob/hands-50.json'),table=require('../../Ceiling/prob/policy-50.json');
const hands=meta.map(x=>Array.from(x.hand,Number));
assert.deepEqual(roles.map(x=>x.id),['e-wolf','e-veil','e-bait','f-bandit','f-listen','f-probe']);
const wolf=(x,h)=>T.choose(2,x,h,.5);
const hash=nm=>require('node:crypto').createHash('sha256').update(fs.readFileSync(path.resolve(__dirname,nm))).digest('hex');
function freeze(x){if(x&&typeof x==='object'){Object.values(x).forEach(freeze);Object.freeze(x);}return x;}
const stats={sha256:Object.fromEntries(['ef.js','build.cjs','verify.cjs','../../../web/table-engine.js','../../Ceiling/prob/hands-50.json','../../Ceiling/prob/policy-50.json'].map(nm=>[nm,hash(nm)])),counter:{},legal:0,episodes:0};
const pair=(k,hand,h)=>roles[k].move({games:20},hand,h,.25);
// Replay each combination of own hand, fixed specialist's hidden hand, and seat.
// The opposing specialist has no fallback and may never reach an absent position.
for(const k of [0,1,2]){
  const wins=[0,0];let paths=0;
  for(const seat of [0,1])for(const [i,x] of hands.entries())for(const [j,y] of hands.entries()){
    const h=[],target=table[meta[j].hand];
    for(;;){
      const me=h.length%2===seat;
      const a=me?(k===2?wolf(x,h):pair(k,x,h)):target[h.join()];
      assert(T.legal(2,h).includes(a));
      if(!a)break;
      h.push(a);
    }
    if(T.settle(seat?[y,x]:[x,y],h).winner===seat)wins[seat]+=meta[i].weight*meta[j].weight;
    paths++;
  }
  const den=2*7776**2;
  stats.counter[k<2?roles[k].id:'grey']={paths,wins,den,pct:100*(wins[0]+wins[1])/den};
  assert.deepEqual(wins,[[52547416,59849398],[41681761,44214447],[8774950,10051010]][k]);
}
let state=0xe5fe8893;
function rng(){
 state=(state+0x9e3779b9)>>>0;
 let x=state;
 x=Math.imul(x^(x>>>16),0x7feb352d);x=Math.imul(x^(x>>>15),0x846ca68b);
 return ((x^(x>>>16))>>>0)/4294967296;
}
// Exercise entire bid range, including histories outside the table, and both
// ends of the RNG interval. All public inputs are immutable while a move is made.
for(const [k,r] of roles.entries()){
 const neutral=freeze(r.create()),counter=freeze({...r.create(),games:20});
 for(let b=12;b<=60;b++)for(const hand of hands){
   const h=freeze(b===12?[]:b>13&&b%2?[13,b]:[b]),legal=T.legal(2,h);
   for(const m of [neutral,counter])for(const u of [0,1-Number.EPSILON]){
     const a=r.move(m,freeze(hand),h,u);
     assert(legal.includes(a));
     assert.equal(a,r.move(m,[...hand].reverse(),h,u));
     if(k<2&&(m.games!==20||(k===1&&h.length<2)))assert.equal(a,wolf(hand,h));
     stats.legal++;
   }
 }
 // Reproducible games, independent memory, no mutation in style/move,
 // exact save/restore each round and all E switches on schedule.
 for(let series=0;series<32;series++){
   const m=r.create();let restored=clone(m);
   for(let j=0;j<64;j++){
    const approach=r.style(freeze(clone(m)));
    assert.equal(approach,r.style(restored));
    if(k<3)assert.equal(approach,r.style({games:j>=20&&j<40?20:0}));
    const dice=[0,1].map(()=>Array.from({length:5},()=>1+Math.floor(6*rng()))),seat=(j+series)%2,h=[];
    for(;;){
      const actor=h.length%2,x=freeze(dice[actor]),u=rng(),visible=freeze(h.slice());
      const a=actor===seat?r.move(freeze(clone(m)),x,visible,u):T.choose(2,x,h,series%2?.15:.69);
      if(actor===seat)assert.equal(a,r.move(restored,x,visible,u));
      assert(T.legal(2,h).includes(a));
      if(a===0)break;h.push(a);
    }
    const won=T.settle(dice,h).winner===seat;
    r.learn(m,seat,freeze(h),won);r.learn(restored,seat,h,won);
    restored=clone(restored);
    assert.deepEqual(m,restored);assert.equal(m.games,j+1);
    assert.deepEqual(neutral,r.create());
    stats.episodes++;
   }
 }
}
// Pair histories with identical game counts but different feedback. Each
// learner must produce at least one different next move on the same hand.
stats.feedback={};
for(const k of [3,4,5]){
 const r=roles[k],a=r.create(),b=r.create();
 for(let i=0;i<(k===5?5:4);i++){
  if(k===3){r.learn(a,1,[14],i===0);r.learn(b,1,[14],i===2);}
  if(k===4){r.learn(a,1,[14],true);r.learn(b,1,[14],false);}
  if(k===5){
   const x=r.move(a,hands[0],[],.3);assert.equal(x,r.move(b,hands[0],[],.3));
   r.learn(a,0,i%2?[x]:[x,x+1],true);r.learn(b,0,i%2?[x,x+1]:[x],true);
  }
 }
 let difference=null;
 for(const h of [[],[14],[16],[18],[20]])for(const hand of hands){
   const x=r.move(a,hand,h,.3),y=r.move(b,hand,h,.3);
   if(x!==y&&!difference)difference={hand,h,x,y};
 }
 assert(difference,r.id+' behavior did not change');stats.feedback[r.id]=difference;
}
const file=path.join(__dirname,'checks.json');
const report=JSON.stringify(stats,null,2)+'\n';
if(process.argv.includes('--write'))fs.writeFileSync(file,report);
else assert.equal(report,fs.readFileSync(file,'utf8'));
console.log('PASS',stats);
