// Reuse the frozen Holdout protocol, changing only the IDs of the PPO actors.
// One Node process, no network. Never modify the earlier result set.
'use strict';
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
const zlib=require('node:zlib'),assert=require('node:assert/strict');
const at=f=>path.resolve(__dirname,f), read=f=>fs.readFileSync(at(f));
const old=f=>'../Coach-Holdout/'+f;
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const seal=JSON.parse(read(old('freeze.json')));
const provenance=JSON.parse(read(old('scores.json')));
assert.equal(sha(read(old('scores.json'))),'c1150ea15f0d8aaa3145321a2071a5ae7f4f1c62700c80ba3554045723b91148');
assert.equal(sha(read(old('freeze.json'))),provenance.seal);
for(const f of ['opponents.cjs','../../web/data.js','../../web/engine.js','../../web/table-engine.js']){
  assert.equal(sha(read(old(f))),seal.hashes[f],f);
}
global.window=global;
for(const key of ['data','engine','table-engine'])require('../../web/'+key+'.js');
const rival=require('../Coach-Holdout/opponents.cjs');
const {opponents,series,size,seed}=provenance;
const draw=(...indices)=>crypto.createHash('shake256',{outputLength:256}).update([seed,...indices].join('/')).digest();
function deal(i,r,g,first){
  const bytes=draw(i,r,g);
  let pos=0;
  function roll(){
    while(bytes[pos]>=252)pos++;
    if(pos>=60)throw Error('No valid rolls');
    return bytes[pos++]%6+1;
  }
  const hands=[0,1].map(()=>Object.freeze(Array.from({length:5},roll).sort()));
  return {seat:(first+g)%2,bytes,hands};
}
const deck=[];
for(const [i,style] of opponents.entries()){
  for(let r=0;r<series;r++){
    const first=draw(i,r)[0]&1;
    for(let g=0;g<size;g++)deck.push({style,r,g,...deal(i,r,g,first)});
  }
}
const header='rival,series,game,seat,dice0,dice1,win,expert,bids_and_open';
const ids=LAB.models.map(x=>x.id);
assert.equal(ids.length,12);
const known=new Set(['full-17','full-29']);
const runsDir=at('runs');
fs.mkdirSync(runsDir,{recursive:true});
function run(id,N){
  const cache=new Map();
  function choose(hand,h,u){
    const k=hand.join('')+'/'+h.join(',');
    if(!cache.has(k))cache.set(k,Dice.infer(id,hand,h,h.length%2).probs);
    const p=cache.get(k);
    let fallback;
    for(let a=0;a<=60;a++)if(p[a]>0){
      fallback=a;u-=p[a];if(u<0)return a;
    }
    return fallback;
  }
  const records=[header];
  let wins=0;
  for(const {style,r,g,seat,bytes,hands} of deck){
    if(r>=N)continue;
    const h=[];
    for(let k=0;k<=48;k++){
      const hand=hands[k%2],u=bytes.readUInt32LE(60+4*k)/4294967296;
      const a=k%2===seat?choose(hand,h,u):rival(style,hand,h,u);
      assert(DiceTable.legal(2,h).includes(a));
      if(!a)break;
      h.push(a);
    }
    const win=Number(DiceTable.settle(hands,h).winner===seat);
    wins+=win;
    records.push([style,r,g,seat,hands[0].join(''),hands[1].join(''),win,0,[...h,0].join(' ')].join(','));
  }
  if(N===series){
    const location='runs/'+id+'.csv.gz';
    const p=at(known.has(id)?old(location):location);
    const body=Buffer.from(records.join('\n')+'\n');
    if(known.has(id)||fs.existsSync(p)){
      assert(zlib.gunzipSync(fs.readFileSync(p)).equals(body),'Replay mismatch: '+id);
    }else fs.writeFileSync(p,zlib.gzipSync(body),{flag:'wx'});
  }
  console.log(id,wins,records.length-1,(100*wins/(records.length-1)).toFixed(3));
}
const pilot=process.argv[2]==='--pilot';
for(const id of ids)run(id,pilot?3:series);
