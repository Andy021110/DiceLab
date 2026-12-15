'use strict';
const fs=require('fs'),path=require('path'),{styles,act}=require('./styles.cjs');
for(const f of ['data','engine','reader-data','robust','net-coach','coaches'])require('../../web/'+f+'.js');
const v1=CoachLab,threshold={trust:.15,probability:.50,skeptic:.69};
const fixed=['full-17','full-29','trust','probability','skeptic','fours','full-43','two-43','two-29','last-17','last-29',...Object.keys(styles)];
const cache=new Map();
function rng(s){return ()=>{s=(s+0x6D2B79F5)|0;let r=Math.imul(s^(s>>>15),1|s);r^=r+Math.imul(r^(r>>>7),61|r);return ((r^(r>>>14))>>>0)/4294967296;};}
function neural(id,hand,h,u) {
 const k=id+'/'+hand.join('')+'/'+h.join(',');
 let p=cache.get(k);
 if(!p){p=Dice.infer(id,hand,h,h.length%2).probs;if(cache.size>=120000)cache.clear();cache.set(k,p);}
 let last;for(let a=0;a<61;a++)if(p[a]>0){last=a;u-=p[a];if(u<0)return a;}return last;
}
function move(id,hand,h,u){
 if(id==='coach-guard')return RobustCoach.choose(hand,h,u);
 if(id in threshold)return DiceTable.choose(2,hand,h,threshold[id]);
 if(id==='fours')return (h.at(-1)||0)<19?19:0;
 if(id in styles)return act(id,hand,h,u);
 return neural(id,hand,h,u);
}
function one(seed,opp,who,snap,mem,seat) {
 const draw=rng(seed);
 const die=()=>{let x;do{x=draw()*4294967296;}while(x>=4294967292);return 1+x%6;};
 const hands=[0,1].map(()=>Array.from({length:5},die).sort());
 const h=[];
 for(let j=0;j<49;j++){
  const hand=hands[j%2],u=draw();
  const a=j%2===seat ? (snap?who.choose(snap,hand,h,u):move(who,hand,h,u)):move(opp,hand,h,u);
  if(!DiceTable.legal(2,h).includes(a))throw Error('illegal '+JSON.stringify({who:who.id,snap,hand,h,a}));
  if(!a)break;
  h.push(a);
 }
 const won=+(DiceTable.settle(hands,h).winner===seat);
 if(snap)who.learn(snap,seat,h,won,mem);
 return won;
}
if(process.argv[2]==='--base'){
 const rows={};
 for(const opp of fixed){
  const scores=[];
  for(const who of ['coach-guard','coach-net','trust','probability']){
   const n=4096;let wins=0;
   for(let i=0;i<n;i++)wins+=one(73533129+i,opp,who,null,null,i%2);
   scores.push(wins/n);
  }
  console.log(opp,scores.map(x=>x.toFixed(3)));rows[opp]=scores;
 }
 fs.writeFileSync(path.join(__dirname,'examples.json'),JSON.stringify(rows,null,2)+'\n');
}
module.exports={one,v1,fixed};
if(process.argv[2]==='--open'){
 const d={};
 for(let id of ['coach-guard','coach-net','trust','probability']){
  let n=Array(61).fill(0);
  for(let a=1;a<=6;a++)for(let b=1;b<=6;b++)for(let c=1;c<=6;c++)for(let e=1;e<=6;e++)for(let f=1;f<=6;f++){
   const hand=[a,b,c,e,f].sort();
   if(id in threshold)n[move(id,hand,[],0)]++;
   else {
    const k=id+hand.join('');
    if(!cache.has(k))cache.set(k,v1.probs({id},hand,[]));
    cache.get(k).forEach((x,i)=>n[i]+=x);
   }
  }
  d[id]=n.map(v=>v/7776);
 }
 fs.writeFileSync(path.join(__dirname,'opening.json'),JSON.stringify(d)+'\n');
}
