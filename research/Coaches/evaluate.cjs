// Pre-specified, fully replayable 2×5 coach panel. Uses the actual browser actors.
'use strict';
const fs=require('fs'), path=require('path'), zlib=require('zlib'), crypto=require('crypto');
global.window=global;
const out=path.join(__dirname,'runs');
fs.mkdirSync(out,{recursive:true});
const web=path.resolve(__dirname,'../../web');
for(const f of ['data','engine','table-engine','reader-data','robust','net-coach','coaches'])require(path.join(web,f+'.js'));
const seed=5319187,series=32,size=128;
const fixtures=['full-17','full-29','trust','probability','skeptic','full-43','two-43','varied','shift','mask','learning'];
const old=fixtures.slice(0,5);
const thresholds={trust:.15,probability:.50,skeptic:.69};
function rng(s){
 return ()=>{s=(s+0x6D2B79F5)|0;let r=Math.imul(s^(s>>>15),1|s);r^=r+Math.imul(r^(r>>>7),61|r);return ((r^(r>>>14))>>>0)/4294967296;};
}
function adaptivePlan(s,u){
 if(!s.length)return +(u<.5);
 const n=[0,0],w=[0,0];for(const x of s){n[x>>1]++;w[x>>1]+=x%2;}
 if(!n[0]||!n[1])return n.indexOf(0);
 const a=n.map((v,i)=>w[i]/v+Math.sqrt(.2*Math.log(s.length)/v));
 return +(a[0]<=a[1]);
}
// Novel opponent occasionally raises one extra pip provided it remains plausible.
function varied(hand,h,u){
 const a=DiceTable.choose(2,hand,h,.35);
 if(!a||a===60||u>=.34)return a;
 const b=a+1,f=(b-1)%6+1,count=hand.filter(v=>v===f||(DiceTable.wild(h)&&v===1)).length;
 return Math.ceil(b/6)-count<=2?b:a;
}
const cache=new Map();
function neural(id,hand,h,u){
 const k=id+'/'+hand.join('')+'/'+h.join(',');
 let p=cache.get(k);
 if(!p){
   p=Dice.infer(id,hand,h,h.length%2).probs;
   if(cache.size>250000)cache.clear();
   cache.set(k,p);
 }
 let last;
 for(let a=0;a<61;a++)if(p[a]>0){last=a;u-=p[a];if(u<0)return a;}
 return last;
}
function play(key,hand,h,u,snapshot){
 if(key in thresholds)return DiceTable.choose(2,hand,h,thresholds[key]);
 if(key==='fours')return h.length&&h.at(-1)>=19?0:19;
 if(key==='varied')return varied(hand,h,u);
 if(snapshot&&key!=='coach-net')return CoachLab.choose(snapshot,hand,h,u);
 return neural(key,hand,h,u);
}
function run(id,savedId=id){
 const rows=[], teacher=id.startsWith('coach-');
 const tic=Date.now();
 for(const [i,scene] of fixtures.entries()){
   for(let rep=0;rep<series;rep++){
     const draw=rng(seed+rep+i*100003),first=+(draw()<.5), mem=CoachLab.fresh(),record=[];
     for(let j=0;j<size;j++){
       const seat=(first+j)%2,roll=()=>{let x;do{x=draw()*4294967296;}while(x>=4294967292);return 1+x%6;};
       const hands=[0,1].map(()=>Array.from({length:5},roll).sort());
       const plan=adaptivePlan(record,draw()),units=Array.from({length:49},draw);
       const rival=scene==='shift'?(j<64?'full-17':'probability'):scene==='mask'?(j<32?'probability':'fours'):scene==='learning'?(plan?'probability':'fours'):scene;
       const snap=teacher?CoachLab.start(id,mem):null,h=[];
       for(let k=0;k<49;k++){
         const p=k%2, isMe=p===seat;
         const a=play(isMe?id:rival,hands[p],h,units[k],isMe?snap:null);
         if(!Number.isInteger(a)||a<0||a>60||(a?a<=(h.at(-1)||12):!h.length))throw Error([id,scene,rep,j,k,a,h]);
         if(!a)break;
         h.push(a);
       }
       const wins=+(DiceTable.settle(hands,h).winner===seat);
       if(teacher)CoachLab.learn(snap,seat,h,wins,mem);
       if(scene==='learning'){record.push(2*plan+1-wins);if(record.length>80)record.shift();}
       rows.push([i,rep,j,seat,hands[0].join(''),hands[1].join(''),wins,snap?.policy||0,rival,...h,0].join(','));
     }
   }
 }
 const meta={id:savedId,seed,series,size,fixtures,columns:'fixtureIndex,seriesIndex,gameIndex,mySeat,dice0,dice1,won,expert,opponent,action1,...,0'};
 const bytes=zlib.gzipSync(JSON.stringify(meta)+'\n'+rows.join('\n')+'\n');
 const file=path.join(out,savedId+'.csv.gz');
 if(fs.existsSync(file)&&!zlib.gunzipSync(bytes).equals(zlib.gunzipSync(fs.readFileSync(file))))throw Error('Archive mismatch: '+file);
 if(!fs.existsSync(file))fs.writeFileSync(file,bytes);
 console.log(savedId,rows.length,'games',Math.round((Date.now()-tic)/100)/10,'s',crypto.createHash('sha256').update(bytes).digest('hex').slice(0,12));
}
const ids=process.argv.slice(2);
if(ids[0]==='--v2'){
 require('../Coach-Transfer/transfer.js');
 global.CoachLab=CoachTransfer;
 for(const key of ['read','scout'])run('coach-'+key,'v2-'+key);
}else for(const id of ids.length?ids:old.concat(CoachLab.list.map(x=>x.id)))run(id);
