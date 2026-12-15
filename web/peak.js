// New live master. Targets are inferred only from the public bids and challenge.
// Never pass hidden dice, opponent labels, outcomes or RNG seeds to the estimator.
(()=>{
 'use strict';
 const v2=window.CoachLab,t=window.PeakTables,net=window.PeakPPO,guard=window.PeakGuard;
 const id='coach-peak',memKey='diceLab.teacher.v3.'+id;
 const faces=t.hands.map(code=>Array.from(code,Number)),index=new Map(t.hands.map((s,i)=>[s,i]));
 const weights=faces.map(hand=>{
   let n=120,j=1;for(let i=1;i<5;i++){j=hand[i]===hand[i-1]?j+1:1;n/=j;}
   return n/7776;
 });
 const rules=t.reps.length, MIX=30+rules, GUARD=MIX+1, PPO=GUARD+1;
 const code=x=>index.get([...x].sort().join(''));
 function exact(k,hand,h){
   const pair=t.roots[k]?.[code(hand)];if(!pair)return null;
   let row=t.nodes[pair[h.length%2]];
   for(let i=h.length%2?0:1;i<h.length;i+=2){
     if(i&&h[i-1]!==row[0])return null;
     let j=1;while(j<row.length&&row[j]!==h[i])j+=2;
     if(j>=row.length)return null;
     row=t.nodes[row[j+1]];
   }
   return row[0];
 }
 function known(threshold,hand,h){
   if(threshold==='mix')return exact(rules,hand,h);
   if(!Number.isFinite(threshold)||threshold<0||threshold>1)throw RangeError('开骰门槛超出范围');
   return exact(t.cut.findIndex(c=>threshold<=c),hand,h);
 }
 // Cache a distribution for each possible bid to which an opponent can respond.
 // For a given hand the best higher bid is independent of the opening threshold.
 const kernels=new Map(),seen=new Map();
 function kernel(h){
   const key=(h.at(-1)||0)+(DiceTable.wild(h)?64:0);
   if(kernels.has(key))return kernels.get(key);
   const probs=[],bids=[],limit=[];
   for(const hand of faces){
     probs.push(RobustCoach.probs(hand,h));
     const b=DiceTable.choose(2,hand,h,0);
     bids.push(b);
     let j=0;
     if(b){
       if(!h.length)j=rules;
       else while(j<rules&&DiceTable.choose(2,hand,h,t.reps[j]))j++;
     }
     limit.push(j);
   }
   const o={probs,bids,limit};kernels.set(key,o);return o;
 }
 const em=new Float32Array(Uint8Array.from(atob(t.em),c=>c.charCodeAt(0)).buffer);
 const residual=t.keys.map((k,i)=>[k,i]).filter(([k])=>!net.ids.includes(k)&&!['trust','probability','skeptic'].includes(k));
 const rStart=rules+1+net.ids.length;
 const prior=[...t.reps.map(x=>[.15,.5,.69].includes(x)?.042:.003),.074,
   ...net.ids.map(()=>.035),...residual.map(([k])=>k==='other'?.095:.015)];
 const sum=x=>x.reduce((a,b)=>a+b,0),norm=sum(prior);
 prior.forEach((x,i)=>prior[i]=x/norm);
 // Marginalize each whole opponent trajectory over the SAME 252 possible hands.
 // A challenge is observed only if the public sequence indicates the opponent
 // ended the hand. The likelihood of our own actions is never multiplied in.
 function evidence(seat,h){
   const key=seat+'/'+h.join(',');
   if(seen.has(key))return seen.get(key);
   const from=1-seat,ctx=from?h[0]-12:0,a=h[from]||0;
   const observations=[];
   for(let i=from;i<=h.length;i+=2)observations.push([kernel(h.slice(0,i)),h[i]||0]);
   const l=new Float64Array(prior.length),prefix=new Float64Array(rules+1);
   for(let j=0;j<faces.length;j++){
     let first=0,last=rules,g=weights[j];
     for(let u=0;u<observations.length;u++){
       const [row,b]=observations[u];
       g*=row.probs[j][b];
       if(b===0)first=Math.max(first,row.limit[j]);
       else if(b===row.bids[j])last=Math.min(last,row.limit[j]);
       else last=0;
       if(!u){
         for(let k=first;k<last;k++)prefix[k]+=weights[j];
         prefix[rules]+=g;
       }
     }
     for(let k=first;k<last;k++)l[k]+=weights[j];
     l[rules]+=g;
   }
   // The neural and miscellaneous models only have calibrated first-step
   // emissions. Score later replies relative to a pooled conditional reference.
   // This is a recognition heuristic, not an exact posterior over arbitrary humans.
   let m=0,z=0;
   for(let i=0;i<=rules;i++){m+=prior[i]*l[i];z+=prior[i]*prefix[i];}
   const extra=observations.length===1?1:Math.max(.001,(z?m/z:0)*.92+.08*(observations[1][1]===0?.65:.015));
   for(let i=0;i<net.ids.length;i++)l[rules+1+i]=extra*net.likelihood(net.ids[i],ctx,a);
   residual.forEach(([,k],i)=>l[rStart+i]=extra*em[(k*49+ctx)*61+a]);
   if(seen.size>=12000)seen.clear();seen.set(key,l);return l;
 }
 const fresh=()=>({...v2.fresh(),belief:prior.slice()});
 const valid=m=>CoachTransfer.valid(m)&&Array.isArray(m.belief)&&m.belief.length===prior.length&&
    m.belief.every(x=>Number.isFinite(x)&&x>=0&&x<=1)&&Math.abs(sum(m.belief)-1)<1e-6;
 let live;
 function memory(){
   if(!live){
     try{const x=JSON.parse(localStorage.getItem(memKey));if(valid(x))live=x;}catch{}
     live??=fresh();
   }
   return live;
 }
 function learn(s,seat,h,won,mem){
   if(s.id!==id)return v2.learn(s,seat,h,won,mem);
   const m=mem||memory();
   if((seat!==0&&seat!==1)||!h.length||!valid(m))throw Error('缺少本局记录');
   DiceTable.legal(2,h);
   const L=evidence(seat,h);
   const p=m.belief.map((x,i)=>(x*.984+prior[i]*.016)*L[i]);
   const total=sum(p);
   const surprise=total<.115*sum(prior.map((x,i)=>x*L[i]));
   m.belief=total>0?p.map(x=>x/total):prior.slice();
   // Keep a broad, recency-weighted fallback even while using a specialist.
   if(surprise)m.score.fill(0);
   const old=m.score.slice();
   CoachTransfer.learn({id:'coach-read'},seat,h,false,m);
   for(let i=0;i<old.length;i++)m.score[i]+=.115*old[i];
   if(!mem)try{localStorage.setItem(memKey,JSON.stringify(m));}catch{}
 }
 function plan(m){
   const w=m.belief,best=w.indexOf(Math.max(...w)),mass=sum(w.slice(0,rules));
   if(mass>.62){
     const pick=w.indexOf(Math.max(...w.slice(0,rules)));
     return w[pick]>.51*mass?30+pick:MIX;
   }
   if(best===rules&&w[best]>.52)return GUARD;
   if(best>rules&&best<rStart){
     if(w[best]>.82)return PPO+best-rules-1;
     const q=w.slice(rules+1,rStart),netMass=sum(q);
     if(netMass>.61){
       // A mistaken match can be expensive. When uncertain, average each
       // candidate's payoff against the plausible neural opponents.
       let gain=-1,choice=-1;
       for(let i=0;i<q.length;i++){
         let u=0;
         for(let j=0;j<q.length;j++)u+=q[j]*net.payoff(net.ids[i],net.ids[j]);
         if(u>gain){gain=u;choice=i;}
       }
       if(gain>.535*netMass)return PPO+choice;
     }
   }
   return CoachTransfer.start('coach-read',m).policy;
 }
 function start(k,mem){
   if(k!==id)return v2.start(k,mem);
   const m=mem||memory();
   if(!valid(m))throw Error('请清除这位教练的记忆');
   return {id,name:'应变',revision:3,games:m.games,stage:m.games?'已观察 '+m.games+' 局，仍在调整':'首次交手',policy:plan(m)};
 }
 function reset(k){
   if(k!==id)return v2.reset(k);
   live=fresh();try{localStorage.removeItem(memKey);}catch{}
 }
 function probs(s,hand,h){
   if(s.id!==id)return v2.probs(s,hand,h);
   const k=s.policy;
   if(k<30)return CoachTransfer.probs(s,hand,h);
   const a=k<=MIX?exact(k-30,hand,h):k===GUARD?guard.choose(hand,h):net.choose(net.ids[k-PPO],hand,h);
   if(!Number.isInteger(a)||!DiceTable.legal(2,h).includes(a))return RobustCoach.probs(hand,h);
   const p=Array(61).fill(0);p[a]=1;return p;
 }
 function choose(s,hand,h,u){
   if(s.id!==id)return v2.choose(s,hand,h,u);
   const p=probs(s,hand,h);let last;
   for(let i=0;i<p.length;i++)if(p[i]>0){last=i;u-=p[i];if(u<0)return i;}
   return last;
 }
 function hint(s,hand,h){
   if(s.id!==id)return v2.hint(s,hand,h);
   if(s.policy<30)return CoachTransfer.hint(s,hand,h);
   const p=probs(s,hand,h),action=p.indexOf(Math.max(...p)),a=action||h.at(-1);
   const f=(a-1)%6+1,wild=f!==1&&DiceTable.wild(h);
   const count=hand.filter(x=>x===f||(x===1&&wild)).length,need=Math.ceil(a/6)-count;
   const reason=(wild?'算上万能的 1，':'')+'你有 '+count+' 颗能算作 '+f+'。'+
    (need<=0?'自己就够数了。':need>5?'再加上对方的五颗也凑不够。':'还差 '+need+' 颗。')+
    '这是把教练这局的打法用在你手上的示范。';
   return {action,reason};
 }
 const adaptive=k=>k===id||v2.adaptive(k);
 const list=[...v2.list,{id,name:'应变',track:'实战赛',desc:'每局结束都看对方怎么叫、何时开。你换打法，它也会重新判断。'}];
 window.PeakCoach=Object.freeze({known,ceilings:t.scores.slice(),cutoffs:t.cut.slice()});
 window.CoachLab=Object.freeze({list,start,fresh,learn,reset,choose,probs,hint,adaptive});
})();

