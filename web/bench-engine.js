// Identical referee in Node and in the offline page. There is no call to live
// localStorage: both opponents get a fresh memory at the start of every series.
window.BenchEngine=(()=>{
 'use strict';
 const roster=[...window.BenchAC,...(window.BenchBD||[]),...(window.BenchEF||[])];
 const find=id=>roster.find(x=>x.id===id);
 const windows=[[1,4],[5,8],...[9,17,25,33,41,49,57].map(i=>[i,i+7])];
 function mix(x){
    x=Math.imul(x^(x>>>16),0x7feb352d);
    x=Math.imul(x^(x>>>15),0x846ca68b);
    return (x^(x>>>16))>>>0;
 }
 function rng(seed){
   let v=seed|0;
   return ()=>{v=(v+0x9e3779b9)|0;return mix(v)/4294967296;};
 }
 function gameSeed(series,round){return mix(series+Math.imul(round+1,0x85ebca6b));}
 function deal(series,round){
   const seed=gameSeed(series,round),random=rng(seed);
   function die(){let x;do{x=random()*4294967296;}while(x>=4294967292);return 1+x%6;}
   const hands=[0,1].map(()=>Array.from({length:5},die).sort());
   const seat=((mix(series^0x341ce9ef)&1)+round)%2;
   return {seed,hands,seat};
 }
 function play(rival,state,id,me,round,draw){
   const {hands,seat,seed}=draw,ref=id==='reference',h=[];
   const approach=rival.style(state);
   // The referee has already rolled. The snapshot takes only memory and our own id.
   const snap=ref?null:CoachLab.start(id,me);
   const units=[rng(mix(seed^0x32a10d56)),rng(mix(seed^0xc72bf3d4))];
   for(let step=0;step<=48;step++){
     const actor=step%2,x=hands[actor].slice(),obs=h.slice();
     const a=actor!==seat?rival.move(state,x,obs,units[1]()):ref?
       PeakCoach.known(rival.threshold,x,obs):CoachLab.choose(snap,x,obs,units[0]());
     if(!DiceTable.legal(2,h).includes(a))throw Error('非法动作 '+rival.id+' / '+id+' / '+a);
     if(a===0){
       const result=DiceTable.settle(hands,h),win=result.winner===seat;
       if(!ref)CoachLab.learn(snap,seat,h.slice(),win,me);
       rival.learn(state,1-seat,h.slice(),!win);
       return {win,h,count:result.count,approach,policy:snap?.policy??null};
     }
     h.push(a);
   }
   throw Error('未成功结算');
 }
 function series(id,seed,pair=['coach-scout','coach-peak']){
   const opp=find(id);
   if(!opp)throw Error('找不到这位公开陪练');
   const versions=[...pair];
   if(Number.isFinite(opp.threshold))versions.push('reference');
   const context=versions.map(()=>[opp.create(),CoachLab.fresh()]);
   const rows=[],bits=[];
   for(let j=0;j<64;j++){
     const draw=deal(seed,j);
     const plays=versions.map((k,i)=>play(opp,context[i][0],k,context[i][1],j,draw));
     const [old,current,oracle]=plays;
     rows.push({round:j+1,seat:draw.seat,hands:draw.hands,old,current,oracle});
     bits.push(+old.win+2*current.win+4*!!oracle?.win);
   }
   return {id,seed,rows,bits};
 }
 const mean=x=>x.reduce((a,b)=>a+b,0)/x.length;
 const rnd=x=>Math.round(x*10000)/10000;
 function dist(x){
   const v=mean(x),n=x.length;
   const err=n>1?1.96*Math.sqrt(x.reduce((s,u)=>s+(u-v)**2,0)/(n*(n-1))):null;
   return [rnd(v),...(err===null?[]:[rnd(v-err),rnd(v+err)])];
 }
 // One sample = a full series, or one triplet of independent series for a group.
 // Within every sample the paired difference is calculated before rounding.
 function summarize(batches,range,hasRef){
   function window(a,b){
     const prev=[],now=[],opt=[],gap=[],delta=[];
     for(const batch of batches){
       let l=0,r=0,o=0;
       for(const bits of batch)for(let i=a-1;i<b;i++){
         l+=bits[i]&1;r+=(bits[i]>>1)&1;o+=(bits[i]>>2)&1;
       }
       const u=100/((b-a+1)*batch.length);
       prev.push(l*u);now.push(r*u);delta.push((r-l)*u);
       if(hasRef){opt.push(o*u);gap.push((o-r)*u);}
     }
     return {a,b,games:(b-a+1)*batches.length*batches[0].length,
       old:rnd(mean(prev)),current:rnd(mean(now)),delta:dist(delta),
       ...(hasRef?{oracle:rnd(mean(opt)),gap:dist(gap)}:{})};
   }
   const cumulative=windows.map(([,b])=>{
     const u=window(1,b);
     return {b,current:u.current,old:u.old,...(hasRef?{loss:rnd((u.oracle-u.current)*b/100),oldLoss:rnd((u.oracle-u.old)*b/100)}:{})};
   });
   return {all:window(1,64),focus:window(...range),first:window(1,8),last:window(57,64),
     halves:[window(1,32),window(33,64)],windows:windows.map(([a,b])=>window(a,b)),cumulative};
 }
 return Object.freeze({find,roster,series,summarize,deal,mix,rng});
})();
