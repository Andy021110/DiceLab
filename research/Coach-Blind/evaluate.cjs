// Local, no network. The once-only seal covers rules, runner, scorer and browser actors.
'use strict';
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib'),crypto=require('node:crypto');
const rival=require('./opponents.cjs');
const fixtures=['echo','pressure','pivot'];
const thresholds={trust:.15,probability:.50,skeptic:.69};
const names=['full-17','full-29',...Object.keys(thresholds),'coach-read','coach-scout','coach-guard','coach-net'];
const seed=163381421, series=32, size=128;
const web=['data','engine','table-engine','reader-data','robust','net-coach','coaches'].map(f=>'../../web/'+f+'.js');
const out=path.join(__dirname,'runs');
const seal=path.join(__dirname,'freeze.json');
const files=['plan.md','opponents.cjs','evaluate.cjs','verify.py',...web];
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const hashes=Object.fromEntries(files.map(f=>[f,sha(fs.readFileSync(path.resolve(__dirname,f)))]));
if(process.argv[2]==='--seal'){
  fs.writeFileSync(seal,JSON.stringify({sealedAt:new Date().toISOString(),node:process.version,hashes},null,2)+'\n',{flag:'wx'});
  console.log('sealed',sha(fs.readFileSync(seal)));
  process.exit(0);
}
if(JSON.stringify(hashes)!==JSON.stringify(JSON.parse(fs.readFileSync(seal)).hashes))throw Error('Source mismatch');
global.window=global;
for(const f of web)require(path.resolve(__dirname,f));
const draw=key=>crypto.createHash('shake256',{outputLength:256}).update(seed+'/'+key).digest();
function deal(i,r,g){
  const seat=(draw(i+'/'+r)[0]+g)%2,bytes=draw([i,r,g].join('/'));
  let cursor=0;
  const roll=()=>{
    while(bytes[cursor]>=252)cursor++;
    if(cursor>=60)throw Error('Draw buffer exhausted');
    return bytes[cursor++]%6+1;
  };
  const hands=[0,1].map(()=>Object.freeze(Array.from({length:5},roll).sort()));
  return {seat,hands,unit:k=>bytes.readUInt32LE(60+4*k)/4294967296};
}
const cache=new Map();
function choose(id,snap,hand,h,u){
  if(Object.hasOwn(thresholds,id))return DiceTable.choose(2,hand,h,thresholds[id]);
  if(snap&&id!=='coach-net')return CoachLab.choose(snap,hand,h,u);
  const key=id+'/'+hand.join('')+'/'+h.join(',');
  let p=cache.get(key);
  if(!p){
    p=Dice.infer(id,hand,h,h.length%2).probs;
    cache.set(key,p);
  }
  let last;
  for(let a=0;a<61;a++)if(p[a]>0){last=a;u-=p[a];if(u<0)return a;}
  return last;
}
fs.mkdirSync(out,{recursive:true});
for(const id of names){
  cache.clear();
  const rows=['rival,series,game,seat,dice0,dice1,win,expert,bids_and_open'];
  for(const [i,style] of fixtures.entries()){
    for(let r=0;r<series;r++){
      const mem=CoachLab.fresh();
      for(let g=0;g<size;g++){
        const {seat,hands,unit}=deal(i,r,g);
        const snap=id.startsWith('coach-')?CoachLab.start(id,mem):null;
        const h=[];
        for(let k=0;;k++){
          const p=k%2,hand=hands[p];
          const a=p===seat?choose(id,snap,hand,h,unit(k)):rival(style,hand,h,unit(k));
          if(!DiceTable.legal(2,h).includes(a))throw Error('Illegal move');
          if(!a)break;
          h.push(a);
        }
        const win=+(DiceTable.settle(hands,h).winner===seat);
        if(snap)CoachLab.learn(snap,seat,h,win,mem);
        rows.push([style,r,g,seat,hands[0].join(''),hands[1].join(''),win,snap?.policy||0,[...h,0].join(' ')].join(','));
      }
    }
  }
  const file=path.join(out,id+'.csv.gz'),records=rows.join('\n')+'\n';
  if(fs.existsSync(file)){
    if(zlib.gunzipSync(fs.readFileSync(file)).toString()!==records)throw Error('Mismatch '+id);
  }else fs.writeFileSync(file,zlib.gzipSync(records),{flag:'wx'});
  console.log(id,rows.length-1,sha(fs.readFileSync(file)));
}
