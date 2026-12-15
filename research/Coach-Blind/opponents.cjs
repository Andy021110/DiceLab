'use strict';
// No other hand, identity, or accumulated match history is passed in.
const face=a=>(a-1)%6+1;
const tails=[[7776,4651,1526,276,26,1],[7776,6752,4192,1632,352,32]];
module.exports=function rival(style,hand,h,u){
  const last=h.at(-1)||12;
  const c=Array(7).fill(0);
  for(const v of hand) c[v]++;
  const wild=!h.some(a=>face(a)===1);
  const extra=f=>+(wild&&f!==1);
  const n=f=>c[f]+c[1]*extra(f);
  const gap=a=>Math.ceil(a/6)-n(face(a));
  const fits=a=>gap(a)<=1+extra(face(a));
  const score=a=>tails[extra(face(a))][Math.max(0,gap(a))]||0;
  if(style==='echo'){
    if(h.length&&!fits(last))return 0;
    if(h.length&&last<=54&&fits(last+6))return last+6;
    let best=0;
    for(let a=last+1;a<=60;a++)if(!best||gap(a)<gap(best))best=a;
    return best&&(!h.length||fits(best))?best:0;
  }
  if(style==='pressure'){
    if(h.length&&!fits(last))return 0;
    let best=0;
    for(let f=1;f<=6;f++){
      const target=Math.max(3,n(f)+1+extra(f))+(u<.25);
      const a=6*(target-1)+f;
      if(a>last&&a>best)best=a;
    }
    return best;
  }
  if(style!=='pivot')throw Error(style);
  if(h.length&&score(last)<2700+650*Math.floor(h.length/2))return 0;
  const seen=[new Set(),new Set()];
  h.forEach((a,i)=>seen[(h.length-i)%2].add(face(a)));
  let best=0,top=-Infinity;
  for(let a=last+1;a<=60;a++){
    const f=face(a);
    const val=score(a)-1600*seen[0].has(f)+800*seen[1].has(f);
    if(val>top){top=val;best=a;}
  }
  return !h.length||top>=2000?best:0;
};
