'use strict';
const blind=require('../Coach-Blind/opponents.cjs');
global.window=global;
require('../../web/table-engine.js');
const styles={echo:0,pivot:0,pressure:.25,varied:.34,plain:0,slight:.2,leap:.6,front:.35,inside:.5,loose:0,strict:0};
function act(id,hand,h,u) {
 if(['echo','pivot','pressure'].includes(id))return blind(id,hand,h,u);
 if(id==='varied'){
   const a=DiceTable.choose(2,hand,h,.35);
   if(!a||a===60||u>=.34)return a;
   const b=a+1,f=(b-1)%6+1,count=hand.filter(v=>v===f||(DiceTable.wild(h)&&v===1)).length;
   return Math.ceil(b/6)-count<=2?b:a;
 }
 if(id==='loose'||id==='strict')return DiceTable.choose(2,hand,h,id==='loose'?.04:.87);
 const n=Array(7).fill(0),last=h.at(-1)||12;
 hand.forEach(f=>n[f]++);
 if(DiceTable.wild(h))for(let f=2;f<=6;f++)n[f]+=n[1];
 if(id==='front'&&h.length<2&&last<20&&u<.35)return 20;
 const gap=Math.ceil(last/6)-n[(last-1)%6+1];
 if(h.length&&gap>(id==='inside'?2:id==='plain'?1:2))return 0;
 let best=0,top=-Infinity;
 for(let f=1;f<=6;f++){
   const base=id==='plain'?1:id==='inside'?1+(u<.5):id==='leap'?2+(u<.6):1+(u<.2);
   const q=Math.max(3,n[f]+base),a=(q-1)*6+f;
   if(a>last&&a<=60){
     const val=id==='inside'?n[f]*10-f:a;
     if(val>top){top=val;best=a;}
   }
 }
 return best;
}
module.exports={styles,act};
if(require.main===module){
 const hands=[],hist=[[]],fs=require('fs');
 for(let a=1;a<=6;a++)for(let b=a;b<=6;b++)for(let c=b;c<=6;c++)for(let d=c;d<=6;d++)for(let e=d;e<=6;e++)hands.push([a,b,c,d,e]);
 for(let a=13;a<=60;a++)hist.push([a]);
 for(let a=13;a<=60;a++)for(let b=a+1;b<=60;b++)hist.push([a,b]);
 const rows={};
 for(const [id,p] of Object.entries(styles)){
   const bytes=Buffer.alloc(hands.length*hist.length*2);let i=0;
   for(const h of hist)for(const hand of hands){
     const a=act(id,hand,h,.9999),b=p?act(id,hand,h,.0001):a;
     for(const v of [a,b])if(v===0?!h.length:v<=(h.at(-1)||12)||v>60)throw Error([id,v,h]);
     bytes[i++]=a;bytes[i++]=b;
   }
   rows[id]=[p,bytes.toString('base64')];
 }
 process.stdout.write(JSON.stringify(rows));
}
