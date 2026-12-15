// One controller and up to six isolated workers. Only the captured web policies
// make decisions. Shared random inputs do not depend on the players or history.
'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {Worker,isMainThread,parentPort,workerData}=require('node:worker_threads');
const assert=require('node:assert/strict');
const at=(...parts)=>path.resolve(__dirname,...parts);
const hash=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const ids=[
  'full-17','two-17','last-17','full-29','two-29','last-29','full-43','two-43','last-43',
  'full-17-s100','full-17-s400','full-17-s1200','coach-net','coach-guard','coach-read','coach-scout'
];
const seed=184632917,series=1000,size=100,chunk=20;
const web=['data','engine','table-engine','reader-data','robust','net-coach','coaches','transfer','coach-current']
  .map(n=>'../../web/'+n+'.js');
const pairs=ids.flatMap((a,i)=>ids.slice(i+1).map(b=>[a,b]));
const files=['play.cjs',...web],sha256=Object.fromEntries(files.map(f=>[f,hash(fs.readFileSync(at(f)))]));
const protocol={ids,seed,series,size,chunk,sha256};
const seal=hash(JSON.stringify(protocol));
function keep(name,data){
  if(fs.existsSync(name)){
    assert.deepEqual(fs.readFileSync(name),Buffer.from(data),'Replay differs: '+name);
  }else{
    fs.writeFileSync(name+'.part',data);
    fs.renameSync(name+'.part',name);
  }
}
const name=i=>String(i).padStart(2,'0');
if(isMainThread){
  const args=process.argv.slice(2),opt=(k,other)=>args.includes(k)?args[args.indexOf(k)+1]:other;
  const jobs=Number(opt('--jobs',4)), raw=opt('--audit-dir',''), audit=raw?path.resolve(raw):'';
  assert(Number.isInteger(jobs)&&jobs>=1&&jobs<=6);
  const index=Number(opt('--block',-1));
  assert(Number.isInteger(index)&&index>=-1&&index<series/chunk);
  const queue=[],start=Date.now();
  fs.mkdirSync(at('runs'),{recursive:true});
  if(audit)fs.mkdirSync(audit,{recursive:true});
  keep(at('protocol.json'),JSON.stringify(protocol,null,2)+'\n');
  const filename=i=>at('runs',name(i)+'.json');
  for(let b=0;b<series/chunk;b++){
    if(index!==-1&&index!==b)continue;
    if(args.includes('--resume')&&fs.existsSync(filename(b))){
      const entry=JSON.parse(fs.readFileSync(filename(b)));
      assert.equal(entry.seal,seal);assert.equal(entry.block,b);
      if(!audit||fs.existsSync(path.join(audit,name(b)+'.bin')))continue;
    }
    queue.push(b);
  }
  console.log('Node',process.version,'seal',seal,'blocks',queue.length,'jobs',jobs,'audit',Boolean(audit));
  const perBlock=chunk*size*pairs.length,total=queue.length;
  function assign(w){
    if(queue.length)w.postMessage(queue.shift());
    else w.postMessage(null);
  }
  let done=0;
  for(let k=0;k<Math.min(jobs,total);k++){
    const w=new Worker(__filename,{workerData:{audit,seal,noCache:args.includes('--no-cache')}});
    w.on('message',({entry,ms,heapMB})=>{
      keep(filename(entry.block),JSON.stringify(entry)+'\n');
      done++;
      const elapsed=(Date.now()-start)/1000;
      console.log(done+'/'+total,'block',entry.block,'ms',ms,'heapMB',heapMB,'games/s',Math.round(done*perBlock/elapsed),'ETA_s',Math.round(elapsed*(total-done)/done));
      assign(w);
    });
    w.on('exit',code=>assert.equal(code,0));
    assign(w);
  }
}else{
  assert.equal(workerData.seal,seal);
  global.window=global;
  for(const f of web)require(at(f));
  assert.deepEqual([...LAB.models,...CoachLab.list].map(x=>x.id).sort(),ids.slice().sort());
  assert.equal(CoachLab.start('coach-scout',CoachLab.fresh()).revision,2);
  assert.equal(CoachLab.start('coach-read',CoachLab.fresh()).revision,2);
  const draw=(...indices)=>crypto.createHash('shake256',{outputLength:256}).update([seed,...indices].join('/')).digest();
  function deal(r){
    const first=draw(r)[0]&1;
    return Array.from({length:size},(_,g)=>{
      const bytes=draw(r,g);let pos=0;
      function roll(){
        while(bytes[pos]>=252)pos++;
        if(pos>=60)throw Error('Insufficient draw bytes');
        return bytes[pos++]%6+1;
      }
      const hands=[0,1].map(()=>Object.freeze(Array.from({length:5},roll).sort()));
      const codes=hands.map(hand=>Number(hand.join('')));
      return {hands,codes,seat:(first+g)&1,bytes};
    });
  }
  // Numeric keys uniquely encode own five sorted dice and all public bids.
  // Long histories are rare and bypass caching. Never memoize a sampled action.
  const actors=new Map(ids.map(id=>{
    const coach=id.startsWith('coach-'),adaptive=CoachLab.adaptive(id);
    const cache=new Map();
    function choose(s,hand,code,h,u){
      if(adaptive||id==='coach-guard')return CoachLab.choose(s,hand,h,u);
      let key=code;
      const cached=!workerData.noCache&&h.length<=6;
      if(cached)for(const a of h)key=key*64+a;
      let dist=cached?cache.get(key):undefined;
      if(!dist){
        const p=coach?CoachLab.probs(s,hand,h):Dice.infer(id,hand,h,h.length%2).probs;
        const from=h.length?h[h.length-1]+1:13;
        let sum=0,last=0;
        for(let a=0;a<=60;a++)if(p[a]>0){sum+=p[a];last=a;}
        if(Math.abs(sum-1)>1e-9)throw Error('Invalid probabilities');
        dist={p,from,sum:coach?1:sum,fallback:coach?last:60};
        if(cached&&cache.size<38000)cache.set(key,dist);
      }
      let t=u*dist.sum;
      if(h.length&&(t-=dist.p[0])<0)return 0;
      for(let a=dist.from;a<=60;a++)if((t-=dist.p[a])<0)return a;
      return dist.fallback;
    }
    return [id,{id,coach,choose}];
  }));
  function play(block){
    const deck=Array.from({length:chunk},(_,i)=>deal(block*chunk+i));
    const bytes=Buffer.allocUnsafe(chunk*size*pairs.length*52);
    let offset=0;
    const scores=pairs.map(([idA,idB])=>{
      const A=actors.get(idA),B=actors.get(idB);
      const counts=[];
      for(const round of deck){
        const mA=A.coach?CoachLab.fresh():null,mB=B.coach?CoachLab.fresh():null;
        let first=0,second=0;
        for(const {hands,codes,seat,bytes:rng} of round){
          const sA=mA?CoachLab.start(idA,mA):null,sB=mB?CoachLab.start(idB,mB):null;
          bytes[offset++]=sA?sA.policy:0;
          bytes[offset++]=sB?sB.policy:0;
          const h=[];
          for(let k=0;k<=48;k++){
            const i=k&1,own=i===seat,u=rng.readUInt32LE(60+4*k)/4294967296;
            const a=(own?A:B).choose(own?sA:sB,hands[i],codes[i],h,u);
            if(!Number.isInteger(a)||!(a===0?h.length>0:a>(h.at(-1)||12)&&a<=60))throw Error('Illegal action');
            bytes[offset++]=a;
            if(a===0)break;
            h.push(a);
          }
          const win=DiceTable.settle(hands,h).winner===seat;
          bytes[offset++]=Number(win);
          if(win){if(seat===0)first++;else second++;}
          if(mA)CoachLab.learn(sA,seat,h,win,mA);
          if(mB)CoachLab.learn(sB,1-seat,h,!win,mB);
        }
        counts.push(first,second);
      }
      return counts;
    });
    const data=bytes.subarray(0,offset);
    if(workerData.audit)keep(path.join(workerData.audit,name(block)+'.bin'),data);
    return {seal,block,transcript:hash(data),scores};
  }
  parentPort.on('message',block=>{
    if(block===null){parentPort.close();return;}
    const start=Date.now(),entry=play(block);
    parentPort.postMessage({entry,ms:Date.now()-start,heapMB:Math.ceil(process.memoryUsage().heapUsed/1048576)});
  });
}
