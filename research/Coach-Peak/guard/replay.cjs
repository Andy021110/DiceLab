// Check the actual browser lookup against every supported branch of Guard.
// All rounded-away mass is charged as a loss in our lower bound and a win
// in the strategy upper bound. The solver is not involved in this traversal.
'use strict';
global.window=global;
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const dir=path.resolve(process.argv[2]);
require(path.join(dir,'peak-guard.js'));
require('../../../web/table-engine.js');
const ref=require('../../Ceiling/guard/scores.json');
assert.equal(PeakGuard.choose([4,1,2,4,3],[]),14);
assert.equal(PeakGuard.choose([1,2,3,4,4],[14,15]),17);
assert.equal(PeakGuard.choose([1,2,3,4,4],[14,19]),0);
assert.equal(PeakGuard.choose([1,2,3,4,4],[15,16]),null);
assert.equal(PeakGuard.choose([1,2,3,4,4],[12]),null);
const buf=fs.readFileSync(path.join(dir,'browser'));
assert.equal(require('node:crypto').createHash('sha256').update(buf).digest('hex'),ref.browserTableHash);
const table=new BigUint64Array(buf.buffer,buf.byteOffset,buf.length/8);
const hands=[],ways=[],rows=[];
const unit=1n<<48n, total=unit*7776n*7776n;
let at=0;
for(let i=0;i<252;i++){
  const hand=[];
  for(let d=1;d<=6;d++)hand.push(...Array(Number(table[at++])).fill(d));
  assert.equal(hand.length,5);
  hands.push(hand);
  ways.push(table[at++]);
}
for(let i=0;i<122*252;i++){
  const row=[];
  for(let b=0;b<=60;b++){
    const m=table[at++];
    if(m)row.push({b,m});
  }
  rows.push(row);
}
assert.equal(at,table.length);
assert.equal(ways.reduce((x,y)=>x+y),7776n);
const start=ways.map((w,j)=>({j,m:w*unit}));
let nodes=0, dropped=0n, win=0n, lose=0n;
function play(i,seat,h,hero,posterior){
  const legal=DiceTable.legal(2,h);
  function settle(j,m){
    const pair=seat?[hands[j],hands[i]]:[hands[i],hands[j]];
    if(DiceTable.settle(pair,h).winner===seat) win+=m;
    else lose+=m;
  }
  if(hero){
    const move=PeakGuard.choose(hands[i],h);
    nodes++;
    if(!legal.includes(move))throw Error(JSON.stringify({i,seat,h,move}));
    if(!move){
      for(const r of posterior)settle(r.j,r.m);
      return;
    }
    h.push(move);
    play(i,seat,h,false,posterior);
    h.pop();
    return;
  }
  const base=((DiceTable.wild(h)?61:0)+(h.at(-1)||0))*252;
  const children=new Map();
  for(const r of posterior){
    let rem=r.m;
    for(const d of rows[base+r.j]){
      const m=(r.m*d.m)>>32n;
      if(!m)continue;
      rem-=m;
      if(!d.b)settle(r.j,m);
      else{
        let list=children.get(d.b);
        if(!list)children.set(d.b,list=[]);
        list.push({j:r.j,m});
      }
    }
    dropped+=rem;
  }
  for(const [b,list] of children){
    assert(legal.includes(b));
    h.push(b);
    play(i,seat,h,true,list);
    h.pop();
  }
}
const out={};
function bounds(label,lo,hi,denom){
  const opt=ref.browser[label];
  assert.equal(opt.denominator,String(denom));
  const cap=BigInt(opt.upper);
  if(label==='balanced')assert((cap-lo)*10000000000n<denom);
  assert(lo<=cap&&lo<=hi&&hi<=denom);
  return {winsAtLeast:String(lo),winsAtMost:String(hi),total:String(denom),
          winRate:[Number(lo)/Number(denom),Number(hi)/Number(denom)],
          optimalityGapAtMostPoints:Number(cap-lo)*100/Number(denom)};
}
let x=0n,y=0n;
for(let seat=0;seat<2;seat++){
  let lo=0n,hi=0n;
  for(let i=0;i<252;i++){
    dropped=win=lose=0n;
    play(i,seat,[],!seat,start);
    assert.equal(win+lose+dropped,7776n*unit);
    lo+=ways[i]*win;
    hi+=ways[i]*(win+dropped);
  }
  out[seat?'second':'first']=bounds(seat?'second':'first',lo,hi,total);
  x+=lo;y+=hi;
}
out.balanced=bounds('balanced',x,y,total*2n);
out.decisions=nodes;
assert(out.balanced.optimalityGapAtMostPoints<1e-6);
console.log(JSON.stringify(out,null,2));
