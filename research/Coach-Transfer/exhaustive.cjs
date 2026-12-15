'use strict';
const assert=require('node:assert/strict');
const {v1}=require('./run.cjs');
require('./transfer.js');
window.CoachLab=null;
const c=CoachTransfer;
let count=0;
for(let a=1;a<=6;a++)for(let b=a;b<=6;b++)for(let d=b;d<=6;d++)for(let e=d;e<=6;e++)for(let f=e;f<=6;f++){
 const hand=Object.freeze([a,b,d,e,f]);
 for(let ctx=0;ctx<49;ctx++){
  const h=Object.freeze(ctx?[12+ctx]:[]);
  for(let k=0;k<30;k++){
   const snap=Object.freeze({id:'coach-scout',policy:k});
   const p=c.probs(snap,hand,h);
   assert(p.length===61&&Math.abs(p.reduce((sum,x)=>sum+x,0)-1)<1e-6);
   for(let t=0;t<61;t++)if(p[t]!==0)assert(p[t]>0&&(t===0?ctx>0:t>12+ctx));
   if(k<=8)assert.deepEqual(p,v1.probs(snap,hand,h));
   count++;
  }
 }
}
assert.equal(count,370440);
console.log('Exhaustive opening checks',count);
