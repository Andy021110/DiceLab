// Public practice on the normal table. Memory is per rival per open tab,
// independent of the frozen test and the browser's persistent coach memory.
window.BenchRoom=(()=>{
 'use strict';
 const base=CoachLab,B=BenchEngine,states=new Map(),find=B.find;
 function record(r){
   let m=states.get(r.id);
   if(!m||m.games>=64){m=r.create();states.set(r.id,m);}
   return m;
 }
 const label=id=>find(id)?.name;
 const ordinal=(r)=>B.roster.indexOf(r);
 const role=id=>{
   const r=find(id);if(!r)return null;
   const face=[3,2,4,1,5,2,5,2,3,4,3,1,3,4,2,5,1,4][ordinal(r)];
   return [face,'专项陪练','第 '+(((states.get(id)?.games||0)%64)+1)+' 局，来吧。'];
 };
 function start(id,memory){
   const r=find(id);if(!r)return base.start(id,memory);
   const m=record(r);
   return {id,bench:true,name:r.name,games:m.games,stage:'专项练习 · 第 '+(m.games+1)+' / 64 局',policy:0};
 }
 function choose(s,x,h,u){
   if(!s.bench)return base.choose(s,x,h,u);
   const r=find(s.id);
   return r.move(record(r),x,h,u);
 }
 function probs(s,x,h){
   if(!s.bench)return base.probs(s,x,h);
   const r=find(s.id),m=states.get(s.id);
   if(!m||s.games!==m.games)throw Error('请从这局保存的对战记录查看出招概率。');
   const p=Array(61).fill(0);
   // Only two opponents randomize. At most six equally likely legal decoys.
   // 60 is divisible by each possible count, so midpoints cover all bins exactly.
   if(h.length<2&&(s.id==='b-bluff'||s.id==='e-bait')){
     const mass=s.id==='b-bluff'?.22:1;
     for(let i=0;i<60;i++)p[r.move(m,x,h,mass*(i+.5)/60)]+=mass/60;
     if(mass<1)p[r.move(m,x,h,.5)]+=1-mass;
     return p.map(v=>Math.round(v*1e13)/1e13);
   }
   p[r.move(m,x,h,.5)]=1;
   return p;
 }
 function learn(s,seat,h,won,m){
   if(!s.bench)return base.learn(s,seat,h,won,m);
   const rival=find(s.id);
   rival.learn(record(rival),seat,h,won);
 }
 function hint(s,x,h){
   if(!s.bench)return base.hint(s,x,h);
   const action=DiceTable.choose(2,x,h,.5);
   const reason=action?'按你手里的骰子，选一个最可能够数的合法叫法。':'上家叫够的机会不到一半，或已经没法再加叫。';
   return {action,reason:reason+'这里是基础概率提示，不会读取对方的手牌或计划。'};
 }
 window.CoachLab=Object.freeze({...base,start,choose,probs,learn,hint,
   reset(k){if(find(k))states.delete(k);else base.reset(k);}});
 return Object.freeze({find,label,role,progress:id=>record(find(id)).games});
})();
