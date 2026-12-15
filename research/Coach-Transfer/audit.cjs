'use strict';
const fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
const {one,v1,fixed}=require('./run.cjs');
require('./transfer.js');
global.CoachLab=null;
const v2=CoachTransfer;
for(const id of ['coach-read','coach-scout']){
 const a=v2.fresh(),b=v2.fresh();
 let locked;
 for(let i=0;i<128;i++){
  const s=v2.start(id,a);
  if(id==='coach-scout'&&i===32)locked={policy:s.policy,score:a.score.slice()};
  if(locked){assert.equal(s.policy,locked.policy);assert.deepEqual(a.score,locked.score);}
  const seat=i%2;
  const h=seat?[i<32?19:15]:[14,i<32?19:15];
  const obs=new Proxy(h,{get(target,k){assert(['0','1'].includes(k));return target[k];}});
  v2.learn(s,seat,obs,true,a);
  v2.learn(s,seat,[...h,21,24,28],false,b);
  assert.deepEqual(a,b);assert.equal(a.games,i+1);
 }
}
for(let k=0;k<30;k++){
 const snap={id:'coach-read',policy:k};
 for(let i=0;i<49;i++){
  const h=i?[12+i]:[],hand=[1,2,3,4,5],p=v2.probs(snap,hand,h);
  assert(p.every((x,a)=>x===0||x>0&&DiceTable.legal(2,h).includes(a)));
  assert(Math.abs(p.reduce((a,b)=>a+b)-1)<1e-6);
  assert.equal(v2.hint(snap,hand,h).action,p.indexOf(Math.max(...p)));
 }
}
function adapt(rec){
 const n=[0,0],w=[0,0];
 for(const x of rec){n[x>>1]++;w[x>>1]+=x%2;}
 if(!n[0]||!n[1])return n.indexOf(0);
 const a=n.map((v,i)=>w[i]/v+Math.sqrt(.2*Math.log(rec.length)/v));
 return +(a[0]<=a[1]);
}
const seed=697125571,series=32,length=128;
const keys=[...fixed.slice(0,15),'shift','mask','learning'];
const result={seed,series,length,rows:{}};
for(const [idx,key] of keys.entries()){
 const scores={};
 for(const id of ['coach-read','coach-scout'])for(const who of [v1,v2]){
  const versions=who===v2?'v2':'v1';
  const plans=Array(30).fill(0),totals=[];
  for(let r=0;r<series;r++){
   const mem=who.fresh(),record=[];
   let wins=0,late=0;
   for(let g=0;g<length;g++){
    const snap=who.start(id,mem);plans[snap.policy]++;
    const plan=key==='learning'?adapt(record):0;
    const name=key==='shift'?(g<64?'full-17':'probability'):key==='mask'?(g<32?'probability':'fours'):key==='learning'?(plan?'probability':'fours'):key;
    const win=one(seed+idx*100003+r*length+g,name,who,snap,mem,(r+g)%2);
    if(key==='learning'){record.push(plan*2+1-win);if(record.length>80)record.shift();}
    wins+=win;if(g>=32)late+=win;
   }
   totals.push([wins,late]);
  }
  const avg=totals.reduce((n,t)=>n+t[0],0)/(series*length);
  scores[id+'-'+versions]={avg,plans,totals};
 }
 result.rows[key]=scores;
 console.log(key,...Object.values(scores).map(r=>(100*r.avg).toFixed(1)));
}
fs.writeFileSync(path.join(__dirname,'development.json'),JSON.stringify(result,null,1)+'\n');
