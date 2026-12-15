// Independent action replay of the first 100-game series of every pair in one block.
// Uses the web UI's full distribution and sampling loop, without the event cache.
'use strict';
const assert=require('node:assert/strict'),crypto=require('node:crypto');
const fs=require('node:fs'),path=require('node:path');
const protocol=require('./protocol.json');
const {ids,size,seed,chunk}=protocol;
const block=Number(process.argv[3]||0);
assert(Number.isInteger(block)&&block>=0&&block<protocol.series/chunk);
const name=String(block).padStart(2,'0');
const archive=require('./runs/'+name+'.json');
if(!process.argv[2])throw Error('Usage: node check-actions.cjs <audit-dir> [block]');
const transcript=fs.readFileSync(path.resolve(process.argv[2],name+'.bin'));
assert.equal(crypto.createHash('sha256').update(transcript).digest('hex'),archive.transcript);
global.window=global;
for(const key of ['data','engine','table-engine','reader-data','robust','net-coach','coaches','transfer','coach-current']){
  require('../../web/'+key+'.js');
}
const r=block*chunk;
const rng=s=>crypto.createHash('shake256',{outputLength:256}).update(s).digest();
const start=rng(seed+'/'+r)[0]%2;
function act(id,coach,hand,h,u){
  if(coach)return CoachLab.choose(coach,hand,h,u);
  const {probs}=Dice.infer(id,hand,h,h.length%2);
  const actions=Dice.legal(h);
  let t=u*actions.reduce((s,a)=>s+probs[a],0);
  for(const a of actions){t-=probs[a];if(t<0)return a;}
  return actions.at(-1);
}
let offset=0,count=0,actions=0;
for(const [i,a] of ids.entries())for(const b of ids.slice(i+1)){
  const mem=[CoachLab.fresh(),CoachLab.fresh()];
  for(let g=0;g<chunk*size;g++){
    if(g>=size){
      offset=transcript.indexOf(0,offset+2)+2;
      assert(offset>1);
      continue;
    }
    const data=rng([seed,r,g].join('/'));
    const dice=Array.from(data.subarray(0,60)).filter(x=>x<252).slice(0,10).map(x=>x%6+1);
    const hands=[dice.slice(0,5).sort(),dice.slice(5).sort()];
    const seat=(start+g)%2,who=seat===0?[a,b]:[b,a];
    const coaches=who.map((id,s)=>id.startsWith('coach-')?CoachLab.start(id,mem[s^seat]):null);
    assert.equal(transcript[offset++],coaches[seat]?.policy||0);
    assert.equal(transcript[offset++],coaches[1-seat]?.policy||0);
    const h=[];
    while(true){
      const turn=h.length%2;
      const action=act(who[turn],coaches[turn],hands[turn].slice(),h.slice(),data.readUInt32LE(60+4*h.length)/2**32);
      assert.equal(transcript[offset++],action);
      actions++;
      if(!action)break;
      h.push(action);
    }
    const {winner}=DiceTable.settle(hands,h);
    assert.equal(transcript[offset++],Number(winner===seat));
    coaches.forEach((snap,s)=>{if(snap)CoachLab.learn(snap,s,h.slice(),s===winner,mem[s^seat]);});
    count++;
  }
}
assert.equal(offset,transcript.length);
assert.equal(count,12000);
console.log('PASS direct web action replay, block',block,count,'games',actions,'actions');
