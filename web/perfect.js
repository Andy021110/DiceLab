// Guided practice only. The human is explicitly told which fixed rival they face.
// This module is separate from the blind master and does not update its memory.
window.PerfectPractice=(()=>{
 'use strict';
 const list=[['practice-50',.5,'灰狼',3],['practice-15',.15,'很少开骰',2],['practice-69',.69,'常开骰',4]]
    .map(([id,p,name,face])=>({id,p,name,face}));
 const find=id=>list.find(t=>t.id===id);
 const hands=PeakTables.hands.map(s=>[...s].map(Number));
 const prior=hands.map(hand=>{
   let n=120;
   for(let f=1;f<=6;f++)for(let j=hand.filter(x=>x===f).length;j>1;j--)n/=j;
   return n;
 });
 const all=prior.map((_,i)=>i),cached=new Map();
 const only1=a=>a%6===1;
 function response(p,a,w){
   const key=p+'/'+a+'/'+w;
   if(!cached.has(key)){
     const h=!a?[]:w||only1(a)?[a]:[13,a];
     cached.set(key,hands.map(x=>DiceTable.choose(2,x,h,p)));
   }
   return cached.get(key);
 }
 // Recompute values for the actual visible history, even when a player chose a
 // different earlier bid. Values are unnormalized integer weights, one hand at a time.
 function solve(p,hand,h){
   DiceTable.legal(2,h);
   let possible=all;
   for(let i=1-h.length%2;i<h.length;i+=2){
     const reply=response(p,h[i-1]||0,DiceTable.wild(h.slice(0,i)));
     possible=possible.filter(j=>reply[j]===h[i]);
   }
   if(!possible.length)throw Error('这段叫骰不符合这位陪练的固定规则。');
   const total=possible.reduce((v,j)=>v+prior[j],0),memo=new Map(),hits=new Map(),options=[];
   function truth(a,w){
     const k=a+64*w;
     if(!hits.has(k)){
       const f=(a-1)%6+1,count=x=>x.filter(v=>v===f||(w&&v===1)).length,miss=Math.ceil(a/6)-count(hand);
       hits.set(k,hands.map(x=>count(x)>=miss));
     }
     return hits.get(k);
   }
   function evaluate(last,w,ids){
     const key=(last+64*w)+'/'+ids.join(',');
     if(memo.has(key))return memo.get(key);
     let action=0,best=-1;
     if(last){
       const ok=truth(last,w);
       best=ids.reduce((v,j)=>v+(ok[j]?0:prior[j]),0);
       if(ids===possible)options.push({a:0,v:best});
     }
     for(let b=(last||12)+1;b<=60;b++){
       const wild=w&&!only1(b),r=response(p,b,wild),ok=truth(b,wild),parts=new Map();
       let value=0;
       for(const j of ids){
         const a=r[j];
         if(!a){if(ok[j])value+=prior[j];continue;}
         if(!parts.has(a))parts.set(a,[]);
         parts.get(a).push(j);
       }
       for(const [a,subset] of parts)value+=evaluate(a,wild&&!only1(a),subset).best;
       if(ids===possible)options.push({a:b,v:value});
       if(value>best){action=b;best=value;}
     }
     const result={action,best};memo.set(key,result);return result;
   }
   const {action,best}=evaluate(h.at(-1)||0,DiceTable.wild(h),possible);
   const other=options.filter(o=>o.a!==action).sort((a,b)=>b.v-a.v);
   return {action,best,total,compare:other.find(o=>o.a===0)||other[0]||null};
 }
 const original=CoachLab;
 function start(id,mem){
   const rival=find(id);
   if(!rival)return original.start(id,mem);
   return {id,name:rival.name,stage:'最优跟练',guided:true,policy:0,games:0};
 }
 const choose=(s,x,h,u)=>find(s.id)?DiceTable.choose(2,x,h,find(s.id).p):original.choose(s,x,h,u);
 function probs(s,x,h){
   if(!find(s.id))return original.probs(s,x,h);
   const row=Array(61).fill(0);row[choose(s,x,h)]=1;return row;
 }
 function hint(s,x,h){
   const rival=find(s.id);
   if(!rival)return original.hint(s,x,h);
   const {action,best,total,compare}=solve(rival.p,x,h);
   const pct=v=>Number((v*100).toFixed(2))+'%';
   const alternative=compare?(compare.a?'改叫 '+Math.ceil(compare.a/6)+' 个 '+((compare.a-1)%6+1):'现在开骰')+
       (compare.v===best?'也一样好。':'的赢面约为 '+pct(compare.v/total)+'。'):'现在只剩开骰。';
   const reason='从现在起一直按最优建议打，这局赢的机会约为 '+pct(best/total)+'。'+
    alternative+'按'+rival.name+'的固定规则，用你的骰子和公开叫法算出。你换招后，下一步会重新算。';
   return {action,reason,best,total};
 }
 window.CoachLab=Object.freeze({...original,start,choose,probs,hint,
   learn:(s,...args)=>{if(!find(s.id))return original.learn(s,...args);}});
 return Object.freeze({list,find,solve});
})();

