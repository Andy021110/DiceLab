'use strict';
// Run the actual bundled decisions across every pair of five-die multisets.
// Check exact rational win weights per seat. Include both ends of every bucket.
require('./load.cjs');
const assert=require('node:assert/strict');
const scores=require('./ceilings.json'),D=DiceTable,C=PeakCoach;
const hands=PeakTables.hands.map(h=>[...h].map(Number));
const w=hands.map(x=>{
 let r=120;for(let v=1;v<=6;v++){let n=x.filter(f=>f===v).length;while(n>1)r/=n--;}
 return r;
});
assert.equal(w.reduce((a,b)=>a+b),7776);
function run(k,level){
 const wins=[0,0],vs=level==='mix'?[.15,.50,.69]:[level];
 const choice={id:'coach-peak',policy:k+30};
 for(const p of vs)for(const seat of [0,1]){
  const cache=new Map();
  for(let i=0;i<252;i++){
   const me=hands[i].slice().reverse();
   for(let j=0;j<252;j++){
    const h=[],op=hands[j];
    for(;;){
     let a;
     if(h.length%2===seat){
      const key=i+'|'+h.join();
      a=cache.get(key);
      if(a===undefined){
       a=C.known(level,me,h);
       assert.equal(CoachLab.choose(choice,me,h,.17),a);
       assert(D.legal(2,h).includes(a));cache.set(key,a);
      }
     }else a=D.choose(2,op,h,p);
     if(a===0)break;
     h.push(a);
    }
    if(D.settle(seat?[op,me]:[me,op],h).winner===seat)wins[seat]+=w[i]*w[j];
   }
  }
 }
 assert.deepEqual(wins,[scores[k].first.wins,scores[k].second.wins]);
 console.log('Verified',level,wins);
}
for(const [k,s] of scores.entries()){
 run(k,s.threshold);
 if(s.through!==undefined&&s.through!==s.threshold)run(k,s.through);
}
assert.equal(C.known(.5,[1,2,3,4,4],[]),16);
assert.equal(C.known(.5,[4,2,1,4,3],[16,17]),22);
assert.equal(C.known(.5,[1,2,3,4,4],[15,17]),null);
assert.equal(PeakGuard.choose([1,2,3,4,4],[]),14);
const left=CoachLab.fresh(),right=CoachLab.fresh();
for(let k=0;k<140;k++){
 const seat=k%2,h=k%2?[16,17,18]:[17,18,19,20];
 for(const m of [left,right])CoachLab.learn(CoachLab.start('coach-peak',m),seat,h,m===left,m);
 assert.deepEqual(left,right);
}
assert.equal(left.games,140);
console.log('All public decisions reproduced. Seat order, off-path rejection and result blindness passed.');

