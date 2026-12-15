// Reconstruct every compact defender state from the actual offline app.
'use strict';
global.window=global;
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const web=path.resolve(__dirname,'../../../web');
require(path.join(web,'robust.js'));
require(path.join(web,'table-engine.js'));
const [out,role]=process.argv.slice(2);
assert(['guard','wolf','browser'].includes(role));
if(role==='browser')for(const file of ['data','engine','reader-data','net-coach','coaches','transfer','coach-current'])
  require(path.join(web,file+'.js'));
const tableSize=2**32;
const strategy={id:'coach-guard',policy:0,games:0};
// For an integer uniform draw, choosing by subtracting the CDF is monotone.
// Locate the last draw at each transition, then check both sides in the actual app.
function browserRow(hand,h,base){
  const p=CoachLab.probs(strategy,hand,h), moves=DiceTable.legal(2,h).filter(a=>p[a]>0);
  const draw=k=>CoachLab.choose(strategy,hand,h,k/tableSize);
  let start=0;
  for(let i=0;i<moves.length;i++){
    const a=moves[i];
    let lo=start,hi=tableSize;
    if(i+1<moves.length){
      while(lo<hi){
        const mid=Math.floor((lo+hi)/2);
        if(draw(mid)<=a)lo=mid+1;else hi=mid;
      }
    }else lo=tableSize;
    assert(lo>start && draw(start)===a && draw(lo-1)===a);
    words[base+a]=BigInt(lo-start);
    start=lo;
  }
  assert.equal(start,tableSize);
}
const words=new BigUint64Array(252*7+2*61*252*61);
let at=0;
const fact=[1,1,2,6,24,120];
const hands=[];
function gen(dice){
  if(dice.length<5){
    for(let f=dice.at(-1)||1;f<=6;f++)gen([...dice,f]);
    return;
  }
  const counts=[1,2,3,4,5,6].map(f=>dice.filter(d=>d===f).length);
  words.set(counts.map(BigInt),at);at+=6;
  words[at++]=BigInt(120/counts.reduce((n,c)=>n*fact[c],1));
  hands.push(dice);
}
gen([]);
assert.equal(hands.length,252);
for(let w=0;w<=1;w++)for(let a=0;a<=60;a++){
  if(!a?!w:(a<13||w&&a%6===1)){at+=252*61;continue;}
  const h=a===0?[]:(w||a%6===1)?[a]:[13,a];
  const legal=DiceTable.legal(2,h);
  for(const hand of hands){
    if(role==='browser')browserRow(hand,h,at);
    else if(role==='guard'){
      const p=RobustCoach.probs(hand,h);
      let sum=0;
      for(let b=0;b<=60;++b){
        const m=Math.round(65535*p[b]);
        if(m)assert(legal.includes(b));
        assert(m>=0 && m<=65535 && m/65535===p[b]);
        words[at+b]=BigInt(m);
        sum+=m;
      }
      assert.equal(sum,65535);
    }else words[at+DiceTable.choose(2,hand,h,.5)]=65535n;
    at+=61;
  }
}
assert.equal(at,words.length);
fs.writeFileSync(out,Buffer.from(words.buffer));
