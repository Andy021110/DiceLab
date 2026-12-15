// Node >=20. Every actor has a fresh process. The nine unchanged actors and
// the pre-seal path never import the update or touch its source file.
'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const zlib=require('node:zlib'), child=require('node:child_process');
const root=__dirname, at=f=>path.resolve(root,f), read=f=>fs.readFileSync(at(f));
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const web=['data','engine','table-engine','reader-data','robust','net-coach','coaches'].map(x=>'../../web/'+x+'.js');
const proposal=['plan.md','opponents.cjs','evaluate.cjs','verify.py'];
const update='../Coach-Transfer/transfer.js';
const updateHash='1985fdfa42f7bdd01dc3c20b736e24d7fa1ebe78dfd7d2934b2efd6e432f136f';
const oldProof=JSON.parse(read('../Coach-Blind/freeze.json')).hashes;
const digests=Object.fromEntries([...proposal,...web].map(f=>[f,sha(read(f))]));
for(const f of web)if(digests[f]!==oldProof[f])throw Error('Original dependency changed: '+f);
const command=process.argv[2];
if(command==='--seal'){
  const record={sealedAt:new Date().toISOString(),node:process.version,hashes:digests,update,updateHash};
  fs.writeFileSync(at('freeze.json'),JSON.stringify(record,null,2)+'\n',{flag:'wx'});
  console.log('Pre-test commitment',sha(read('freeze.json')));
  process.exit(0);
}
const seal=JSON.parse(read('freeze.json'));
if(JSON.stringify(seal.hashes)!==JSON.stringify(digests)||seal.update!==update||seal.updateHash!==updateHash)
  throw Error('Commitment mismatch');
const rates={trust:.15,probability:.50,skeptic:.69};
const ids=['full-17','full-29',...Object.keys(rates),'coach-read','coach-scout','coach-guard','coach-net','v2-read','v2-scout'];
const fixtures=['cut','lot','ladder','signal','veil'];
const seed=992953171,series=32,size=128;
const files=id=>'runs/'+id+'.csv.gz';
const verifyUpdate=()=>{if(sha(read(update))!==updateHash)throw Error('Unexpected update');};
if(['--run','--replay'].includes(command)){
  verifyUpdate();
  const replay=command==='--replay';
  if(!replay)fs.mkdirSync(at('runs'),{recursive:true});
  const hashes={};
  for(const id of ids){
    child.execFileSync(process.execPath,[__filename,'--actor',id,command],{stdio:'inherit'});
    hashes[files(id)]=sha(read(files(id)));
  }
  const manifest=JSON.stringify({seal:sha(read('freeze.json')),hashes},null,2)+'\n';
  if(replay||fs.existsSync(at('runs.json'))){
    if(manifest!==read('runs.json').toString())throw Error('Unexpected run hash');
  }else fs.writeFileSync(at('runs.json'),manifest,{flag:'wx'});
  console.log(replay?'Reproduced':'Recorded',ids.length*fixtures.length*series*size,'games',sha(read('runs.json')));
  process.exit(0);
}
const id=process.argv[3];
if(command!=='--actor'||!ids.includes(id)||!['--run','--replay'].includes(process.argv[4]))throw Error('Expected --seal, --run or --replay');
global.window=global;
for(const f of web)require(at(f));
const second=id.startsWith('v2-');
if(second){verifyUpdate();require('../Coach-Transfer/transfer.js');}
const actor=second?window.CoachTransfer:id.startsWith('coach-')?window.CoachLab:null;
if((second||id.startsWith('coach-'))&&!actor)throw Error('Missing policy');
const role=id.replace(/^v2-/,'coach-');
const rival=require('./opponents.cjs');
const draw=(...indices)=>crypto.createHash('shake256',{outputLength:256}).update([seed,...indices].join('/')).digest();
const cache=new Map();
function act(snap,hand,h,u){
  if(actor)return actor.choose(snap,hand,h,u);
  if(Object.hasOwn(rates,id))return DiceTable.choose(2,hand,h,rates[id]);
  const key=hand.join('')+'/'+h.join(',');
  if(!cache.has(key))cache.set(key,Dice.infer(id,hand,h,h.length%2).probs);
  let fallback;
  const p=cache.get(key);
  for(let a=0;a<=60;a++)if(p[a]>0){fallback=a;u-=p[a];if(u<0)return a;}
  return fallback;
}
const records=['rival,series,game,seat,dice0,dice1,win,expert,bids_and_open'];
for(const [i,style] of fixtures.entries()){
  for(let r=0;r<series;r++){
    const mem=actor?actor.fresh():null;
    const first=draw(i,r)[0]&1;
    for(let g=0;g<size;g++){
      const seat=(first+g)%2,bytes=draw(i,r,g);
      let pos=0;
      function roll(){
        while(bytes[pos]>=252)pos++;
        if(pos>=60)throw Error('Insufficient draw bytes');
        return bytes[pos++]%6+1;
      }
      const hands=[0,1].map(()=>Object.freeze(Array.from({length:5},roll).sort()));
      const snap=actor?actor.start(role,mem):null;
      const plan=actor?snap.policy:0;
      if(!Number.isSafeInteger(plan))throw Error('Missing policy ID');
      const h=[];
      for(let k=0;k<=48;k++){
        const hand=hands[k%2],u=bytes.readUInt32LE(60+4*k)/4294967296;
        const history=Object.freeze([...h]);
        const a=k%2===seat?act(snap,hand,history,u):rival(style,hand,history,u);
        if(!DiceTable.legal(2,h).includes(a))throw Error('Illegal action');
        if(!a)break;
        h.push(a);
      }
      const win=Number(DiceTable.settle(hands,h).winner===seat);
      if(actor)actor.learn(snap,seat,Object.freeze(h),Boolean(win),mem);
      records.push([style,r,g,seat,hands[0].join(''),hands[1].join(''),win,plan,[...h,0].join(' ')].join(','));
    }
  }
}
const file=files(id),text=records.join('\n')+'\n';
if(process.argv[4]==='--replay'||fs.existsSync(at(file))){
  if(zlib.gunzipSync(read(file)).toString()!==text)throw Error('Nonreproducible '+id);
}else fs.writeFileSync(at(file),zlib.gzipSync(text),{flag:'wx'});
console.log(id,records.length-1,sha(read(file)));
