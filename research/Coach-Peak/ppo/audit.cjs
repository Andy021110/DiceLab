'use strict';
// Browser-role replay. Fixed, known id only for this diagnostic. Never expose
// that parameter from the opposing seat to the adaptive deployment.
const assert=require('node:assert/strict'),fs=require('fs'),path=require('path'),crypto=require('crypto');
const root=path.resolve(__dirname,'../../..');
const {one}=require(path.join(root,'research/Coach-Transfer/run.cjs'));
const dir=process.argv[2]&&process.argv[2]!=='--write'?path.resolve(process.argv[2]):__dirname;
const file=path.join(dir,'ppo.js');
require(file);
const fit=JSON.parse(fs.readFileSync(path.join(dir,'table.json')));
assert.equal(crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex'),fit.tableSHA256);
const old=Buffer.from(fit.old,'base64');
const hands=[],weights=[],index=new Map();
function enumerate(h,w){
 if(h.length===5){const i=hands.length;hands.push(h);weights.push(w/7776);index.set(h.join(''),i);return;}
 for(let d=h.at(-1)||1;d<=6;d++)enumerate([...h,d],w*(h.length+1)/(1+h.filter(x=>x===d).length));
}
enumerate([],1);
assert.equal(hands.length,252);
assert(Math.abs(weights.reduce((s,x)=>s+x,0)-1)<1e-12);
function baseline(k,hand,h) {
 if(h.length>1)return 0;
 return old[(k*49+(h.length?h[0]-12:0))*252+index.get(hand.join(''))];
}
const base={choose:(snap,hand,h)=>baseline(snap.k,hand,h),learn(){}},peak={choose:PeakPPO.choose,learn(){}};
const m=JSON.parse(fs.readFileSync(path.join(dir,'matrix.json')));
for(let i=0;i<m.ids.length;i++)for(let j=0;j<m.ids.length;j++)
  assert.equal(PeakPPO.payoff(m.ids[i],m.ids[j]),m.wins[i][j]/m.n);
const count=8192,seed0=17702289;
const rows=[];
for(let k=0;k<fit.players.length;k++){
 const row=fit.players[k],id=row.id;
 assert.equal(PeakPPO.ids[k],id);
 let worstError=0,lines=0,choices=0,thirds=0;
 for(let c=0;c<49;c++){
   const h=c?[c+12]:[],s=new Float64Array(61);
   for(let i=0;i<252;i++){
     const hand=hands[i],a=PeakPPO.choose(id,hand,h);
     assert.equal(a,PeakPPO.choose(id,[...hand].reverse(),h));
     assert(DiceTable.legal(2,h).includes(a));
     if(a)for(let b=a+1;b<=60;b++){
       const reply=[...h,a,b],second=PeakPPO.choose(id,hand,reply);
       assert(DiceTable.legal(2,reply).includes(second));
       lines++;
       if(second){
         choices++;
         for(let d=second+1;d<=60;d++){
           const more=[...reply,second,d],third=PeakPPO.choose(id,hand,more);
           assert(DiceTable.legal(2,more).includes(third));
           if(third)thirds++;
         }
       }
     }
     if([0,1,2,3,4,5,6,7,8,12,17,25,48].includes(c)){
       const p=Dice.infer(id,hand,h,h.length).probs;
       for(let t=0;t<61;t++)s[t]+=weights[i]*p[t];
     }
   }
   if(s.some(x=>x>0)){
    for(let t=0;t<61;t++)worstError=Math.max(worstError,Math.abs(s[t]-PeakPPO.likelihood(id,c,t)));
   }
 }
 assert.equal(choices,row.extraActions);
 assert.equal(thirds,row.thirdActions);
 assert(worstError<4e-8);
 let before=0,after=0,swaps=0;
 for(let j=0;j<count;j++){
   const seed=(seed0+Math.imul(k*count+j,0x9e3779b9))>>>0;
   const x=one(seed,id,base,{k},null,j%2);
   const y=one(seed,id,peak,id,null,j%2);
   before+=x;after+=y;swaps+=(x-y)**2;
 }
 const diff=(after-before)/count,half=1.96*Math.sqrt((swaps/count-diff*diff)/(count-1));
 assert(Math.abs(before/count-row.baseline[2])<.032);
 assert(Math.abs(after/count-row.improved[2])<.032);
 rows.push({id,before,after,delta:diff,lo:diff-half,hi:diff+half,worstError,lines,choices,thirds});
 console.log(id,before,after,'delta pp',+(100*diff).toFixed(2),'half',+(100*half).toFixed(2));
}
const summary={tableSHA256:fit.tableSHA256,seed0,count,rows};
const str=JSON.stringify(summary,null,2)+'\n',out=path.join(dir,'audit.json');
if(process.argv.includes('--write'))fs.writeFileSync(out,str);
else assert.equal(fs.readFileSync(out,'utf8'),str);

