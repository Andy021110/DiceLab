// Offline counter to the published specialist for a fixed 50% rule.
// Optimize over the specialist's observable tree, never an individual hidden hand.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
global.window=global;
require('../../../web/table-engine.js');
const policy=require('../../Ceiling/prob/policy-50.json');
const catalog=require('../../Ceiling/prob/hands-50.json');
const hands=catalog.map(x=>[...x.hand].map(Number)),weights=catalog.map(x=>x.weight);
const all=hands.map((_,i)=>i),pol=catalog.map(x=>policy[x.hand]);
assert.equal(hands.length,252);assert.equal(weights.reduce((a,b)=>a+b),7776);
const mass=ids=>ids.reduce((s,j)=>s+weights[j],0);
function responses(h,ids){
 const branches=new Map(),key=h.join();
 for(const j of ids){
    const b=pol[j][key];if(b===undefined)return null;
    if(!branches.has(b))branches.set(b,[]);
    branches.get(b).push(j);
 }
 return branches;
}
let nodes=0;
function tree(h,ids){
 const raise=[];
 for(const a of DiceTable.legal(2,h)){
   if(!a)continue;
   const replies=responses([...h,a],ids);
   if(!replies)continue;
   const next=[],open=replies.get(0)||[];
   for(const [b,idx] of replies)if(b)next.push(tree([...h,a,b],idx));
   raise.push({a,next,open,w:DiceTable.wild([...h,a])});
 }
 nodes++;
 return {h,ids,raise,w:DiceTable.wild(h)};
}
const first=tree([],all),second=[...responses([],all)].map(([a,idx])=>tree([a],idx));
const ti=h=>h.join(),rows=new Map(),scores=[[0,0],[0,0]];
function record(x,i){
 const k=ti(x.node.h);
 if(!rows.has(k))rows.set(k,Array(hands.length).fill('.'));
 const token=String.fromCharCode(65+x.a);
 assert(rows.get(k)[i]==='.'||rows.get(k)[i]===token);
 rows.get(k)[i]=token;
 if(x.a)for(const child of x.next)record(child,i);
}
for(const i of all){
 const hit=(a,w,j)=>{
  const f=(a-1)%6+1;
  const cnt=hand=>hand.reduce((n,v)=>n+Number(v===f||(v===1&&w)),0);
  return cnt(hands[i])+cnt(hands[j])>=Math.ceil(a/6);
 };
 const visit=(x,force)=>{
   const {h,ids,raise,w}=x;
   let best={node:x,a:0,v:h.length&&(!force)?mass(ids.filter(j=>!hit(h.at(-1),w,j))):-1};
   for(const {a,next,open,w:wild} of raise){
     if(force!==undefined&&force!==a)continue;
     const children=next.map(n=>visit(n));
     const v=mass(open.filter(j=>hit(a,wild,j)))+children.reduce((t,r)=>t+r.v,0);
     if(v>best.v)best={node:x,a,v,next:children};
   }
   assert(best.v>=0&&best.v<=mass(ids));
   return best;
 };
 for(const x of [first,...second]){
   for(const mode of [0,1]){
     const p=visit(x,mode?DiceTable.choose(2,hands[i],x.h,.5):undefined);
     scores[mode][x.h.length]+=weights[i]*p.v;
     // The veil's first move is supplied at runtime by DiceTable, never
     // overwrite the unrestricted counter's opening with that forced move.
     if(!mode)record(p,i);
     else if(p.a)for(const child of p.next)record(child,i);
   }
 }
}
const alphabet='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz';
const data=Object.fromEntries([...rows].map(([key,row])=>[key,row.map(c=>c==='.'?'.':alphabet[c.charCodeAt(0)-65]).join('')]));
const table=JSON.stringify(data);
const f=path.join(__dirname,'ef.js');
const text=fs.readFileSync(f,'utf8');
const newText=text.replace(/^ const counter=.*;$/m,' const counter='+table+';');
assert(newText.includes(' const counter='+table+';'));
if(process.argv.includes('--write'))fs.writeFileSync(f,newText);else assert(newText===text,'Counter differs, run build.cjs --write');
console.log({nodes,rows:rows.size,bytes:table.length,scores,percent:scores.map(y=>100*(y[0]+y[1])/(2*7776**2))});
