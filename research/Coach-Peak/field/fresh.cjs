// Three novel transfer tests. None sees game index, hidden dice or rival identity.
'use strict';
const face = a=> (a-1)%6+1;
const qty = a=> Math.ceil(a/6);
function tail(k,p) {
  // P(at least k successes in 5 with event probability p)
  if(k<=0)return 1;
  let q=0;
  for(let j=k;j<=5;j++) q += [1,5,10,10,5,1][j]*p**j*(1-p)**(5-j);
  return q;
}
module.exports = function rival(id,hand,h,u) {
  const last = h.at(-1)||12;
  if(last===60)return 0;
  // Identical first public moves, sharply different responses to a re-raise.
  if (id==='stop' || id==='press') {
    if (h.length<=1) return DiceTable.choose(2,hand,h,.50);
    if (id==='stop') return 0;
  } else if (id!=='tracker') throw Error(id);
  // A simple subjective model of the other person's dice. The tracker
  // upweights every face the opponent has named so far; press keeps fair odds.
  const mass=[0,1,1,1,1,1,1], counts=[0,0,0,0,0,0,0];
  for (const x of hand) counts[x]++;
  if (id==='tracker') for (let i=h.length-1; i>=0;i-=2) mass[face(h[i])] += 2;
  const denom = mass.reduce((a,b)=>a+b);
  const wild = DiceTable.wild(h);
  function support(a) {
    const f=face(a), extra=Number(wild && f!==1);
    const p=(mass[f]+extra*mass[1])/denom;
    return tail(qty(a)-counts[f]-extra*counts[1],p);
  }
  if (id==='press') {
    if (support(last)<.10) return 0;
    // Choose the largest bid with at least 17% support.
    for(let b=60;b>last;b--) if(support(b)>=.17) return b;
    return 0;
  }
  let best=last+1;
  for(let b=best+1;b<=60;b++) if(support(b)>support(best)) best=b;
  if (!h.length) return best;
  return 1-support(last)>=support(best) ? 0 : best;
};
