'use strict';
// Pure, memoryless challengers. A hand, its public bids and a unit uniform draw
// are the complete observation. In particular, the style never sees the actor ID.
const face=a=>(a-1)%6+1, qty=a=>Math.ceil(a/6);
const tails=[[7776,4651,1526,276,26,1],[7776,6752,4192,1632,352,32]];
const masks=[1,2,4,8,16,32,3,5,9,17,33];
const memo=new Map();
function conditional(reported){
  if(memo.has(reported))return memo.get(reported);
  const table=Object.fromEntries(masks.map(mask=>[mask,Array(6).fill(0)]));
  // Reweight the 6^5 possible opposing hands by support for the last bid.
  for(let d=0;d<7776;d++){
    const dice=[];
    for(let k=0,z=d;k<5;k++,z=Math.floor(z/6))dice.push(1<<(z%6));
    function hits(mask){
      let n=0;
      for(const x of dice)if(x&mask)n++;
      return n;
    }
    const weight=(1+hits(reported))**2;
    for(const m of masks)table[m][hits(m)]+=weight;
  }
  for(const t of Object.values(table))for(let n=4;n>=0;n--)t[n]+=t[n+1];
  memo.set(reported,table);
  return table;
}
module.exports=function rival(style,hand,h,u){
  const prev=h.at(-1)||12;
  if(prev===60)return 0;
  const active=!h.some(a=>face(a)===1);
  const c=Array(7).fill(0);
  for(const x of hand)c[x]++;
  const extra=f=>Number(active&&f!==1);
  const missing=a=>Math.max(0,qty(a)-c[face(a)]-extra(face(a))*c[1]);
  const odds=a=>tails[extra(face(a))][missing(a)]||0;
  const first=prev+1;
  const rank=(score,high=false)=>{
    let best=first,top=score(first);
    for(let a=first+1;a<=60;a++){
      const s=score(a);
      if(s>top||(high&&s===top)){best=a;top=s;}
    }
    return [best,top];
  };
  if(style==='cut'){
    if(h.length&&odds(prev)<3300)return 0;
    const [best,top]=rank(a=>odds(a)<1000?0:odds(a)+2200*Number(active&&face(a)===1)+350*(qty(a)-qty(first)));
    return h.length&&top<3000?0:best;
  }
  if(style==='lot'){
    if(h.length&&odds(prev)<900)return 0;
    const options=[];
    if(h.length)options.push([0,2*(7776-odds(prev))]);
    for(let a=first;a<=60;a++)if(odds(a)>1000)options.push([a,odds(a)-1000]);
    const mass=options.reduce((sum,e)=>sum+e[1],0);
    if(mass===0)return 0;
    let ticket=Math.floor(u*mass);
    for(const [a,w] of options){
      if(ticket<w)return a;
      ticket-=w;
    }
    throw Error('Ticket out of range');
  }
  if(style==='ladder'){
    const jump=qty(prev)-qty(h.at(-2)||12);
    if(h.length&&odds(prev)<(jump>=2?5500:3100))return 0;
    const threshold=h.length?3100:4800;
    for(let a=first;a<=60;a++)if(odds(a)>=threshold)return a;
    return h.length?0:rank(odds)[0];
  }
  if(style==='signal'){
    const mask=a=>(1<<(face(a)-1))|extra(face(a));
    const t=conditional(h.length?mask(prev):0);
    const denom=t[1][0];
    const support=a=>t[mask(a)][missing(a)]||0;
    if(h.length&&100*support(prev)<50*denom)return 0;
    const [best,top]=rank(support,true);
    return h.length&&100*top<53*denom?0:best;
  }
  if(style!=='veil')throw Error('Unknown challenger');
  const repeat=h.length>=3&&face(prev)===face(h.at(-3));
  if(h.length&&(h.length>=4||odds(prev)<(repeat?1500:2550)))return 0;
  // The next six legal bids contain exactly the cheapest bid on each face
  // that can still be announced.
  const pool=[];
  for(let a=first;a<=Math.min(60,first+5);a++)pool.push(a);
  pool.sort((a,b)=>odds(b)-odds(a)||a-b);
  if(h.length&&odds(pool[0])<1500)return 0;
  return u<.5&&pool.length>1&&odds(pool[1])>=1500?pool[1]:pool[0];
};
