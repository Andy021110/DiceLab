// Frozen per-hand snapshots. Only the opponent's first public action updates a reader.
(() => {
 'use strict';
 const d=window.CoachReaderData;
 const list=[
   d&&{id:'coach-read',name:'识招',track:'实战赛',desc:'每局留意你的第一步。试着中途换个叫法，看它何时跟上。'},
   d&&{id:'coach-scout',name:'研判',track:'研究赛',desc:'先陪你试 32 局，再锁定一套对策。看看你能不能反过来骗它。'},
   window.RobustCoach&&{id:'coach-guard',name:'守衡',track:'实战赛',desc:'同一手骰子也可能换着叫。练习判断该跟还是该开。'},
   window.CoachNetWeights&&{id:'coach-net',name:'锐锋',track:'实战赛',desc:'和多种对手练出来的神经网络。试试看，连续叫 4 个 1 还能赢吗？'}
 ].filter(Boolean);
 const b64=s=>Uint8Array.from(atob(s),x=>x.charCodeAt(0));
 const actions=d?b64(d.actions):null, emission=d?new Float64Array(b64(d.emissions).buffer):null;
 const handIndex=new Map(LAB.responses.handCodes.map((v,i)=>[v,i]));
 const adaptive=id=>id==='coach-read'||id==='coach-scout';
 const fresh=()=>({games:0,score:[0,0,0,0,0,0]});
 const memory=new Map(),storage=id=>'diceLab.teacher.v1.'+id;
 function load(id) {
   if(!memory.has(id)){
     const v=fresh();
     try{
       const data=JSON.parse(localStorage.getItem(storage(id)));
       if(Number.isSafeInteger(data?.games)&&data.games>=0&&Array.isArray(data.score)&&data.score.length===6&&
          data.score.every(x=>Number.isFinite(x)&&Math.abs(x)<1e6))Object.assign(v,{games:data.games,score:data.score});
     }catch{}
     memory.set(id,v);
   }
   return memory.get(id);
 }
 function reset(id){
   memory.delete(id);
   try{localStorage.removeItem(storage(id));}catch{}
 }
 const params=id=>d.fit[id==='coach-read'?'read':'scout'];
 function expert(id,m){
   const p=params(id),top=Math.max(...m.score);
   const w=m.score.map(t=>Math.exp((t-top)*p.temp));
   const utility=d.wr.map(row=>row.reduce((s,x,j)=>s+w[j]*x,0));
   return utility.indexOf(Math.max(...utility));
 }
 function start(id,mem){
   const role=list.find(item=>item.id===id);
   if(!role)throw Error('教练未安装');
   const m=mem||load(id), n=m.games;
   const stage=id==='coach-read'?(n?'已观察 '+n+' 局':'从这一局开始观察'):
     id==='coach-scout'?(n>=d.booth?'已锁定打法':'观察中 · '+n+' / '+d.booth+' 局'):'固定打法';
   return {id,name:role.name,stage,games:n,policy:adaptive(id)?expert(id,m):0};
 }
 function learn(snap,seat,h,won,mem){
   const id=snap.id,m=mem||load(id);
   if(adaptive(id)&&(id==='coach-read'||m.games<d.booth)){
     const context=seat===1?0:h[0]-12,a=seat===1?h[0]:h[1]||0;
     const p=params(id),e=m.score.map((_,i)=>Math.log((1-p.mix)*emission[(i*49+context)*61+a]+p.mix/49));
     const mx=Math.max(...e);
     m.score=m.score.map((s,i)=>s*p.alpha+(e[i]-mx));
   }
   m.games++;
   if(!mem)try{localStorage.setItem(storage(id),JSON.stringify(m));}catch{}
 }
 function index(hand){
   const c=[0,0,0,0,0,0];
   for(const v of hand)c[v-1]++;
   const i=handIndex.get(c.join(''));
   if(i===undefined)throw Error('需要五颗骰子');
   return i;
 }
 function probs(snap,hand,h){
   if(snap.id==='coach-net')return Dice.infer('coach-net',hand,h,h.length%2).probs;
   if(snap.id==='coach-guard')return Array.from(RobustCoach.probs(hand,h));
   const a=h.length>1?0:actions[(snap.policy*49+(h.length?h[0]-12:0))*252+index(hand)];
   if(!(a>=0&&a<=60&&(a===0?h.length>0:a>(h.at(-1)||12))))throw Error('教练未能选择合法动作');
   const p=Array(61).fill(0);p[a]=1;return p;
 }
 function choose(snap,hand,h,u){
   const p=probs(snap,hand,h);
   let last;
   for(let a=0;a<p.length;a++)if(p[a]>0){
     last=a;u-=p[a];if(u<0)return a;
   }
   return last;
 }
 function hint(snap,hand,h){
   const p=probs(snap,hand,h);
   const action=p.indexOf(Math.max(...p)),a=action||h.at(-1),q=Math.ceil(a/6),f=(a-1)%6+1;
   const wild=DiceTable.wild(h)&&f!==1;
   const n=hand.filter(v=>v===f||wild&&v===1).length,need=q-n;
   const intro='你手里有 '+n+' 个 '+f+'。'+(need<=0?'自己就够数了。':(need>5?'对方五颗骰子全算上也不够。':'还需要对手有至少 '+need+' 个。'));
   const mode=adaptive(snap.id)?
       (!action&&h.length>1?'这套打法只叫一次。对手再加，就开骰。':
         action?'它会在对手加叫后直接开骰。':'这套打法会直接质疑上家。'):
       '同样的局面，它最常选这一招。';
   return {action,reason:intro+mode};
 }
 window.CoachLab=Object.freeze({list,start,learn,reset,probs,choose,hint,fresh,adaptive});
})();
