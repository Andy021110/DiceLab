// Assesses two blinded players on a common, fixed 16-player field.
// node match.cjs              replay and verify
// node match.cjs --no-cache   also disable the static PPO distribution cache
// node match.cjs --smoke      quick, separate random stream, legacy vs legacy
// node match.cjs --write      create the published results once
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');
const at = (...parts) => path.resolve(__dirname, ...parts);
const sha256 = data => crypto.createHash('sha256').update(data).digest('hex');
const args = new Set(process.argv.slice(2));
for (const a of args) assert(['--smoke','--write','--no-cache','--pilot','--history','--fresh'].includes(a),a);
const group=args.has('--history')?'history':args.has('--fresh')?'fresh':'';
assert(!group || !['--smoke','--pilot'].some(a=>args.has(a)));
assert(!(args.has('--history') && args.has('--fresh')));
const output=at(group);
const smoke = args.has('--smoke'), pilot = args.has('--pilot'), write = args.has('--write');
assert(!(smoke && pilot) && !(write && (smoke || pilot)));
const audit = process.env.DICE_FIELD_AUDIT;
if (audit) fs.mkdirSync(audit,{recursive:true});
const oldId = 'coach-scout', newId = smoke ? 'coach-read' : 'coach-peak';
const roster = require('../../RoundRobin/protocol.json');
const { size } = roster;
const ids = group==='history'?['cut','lot','ladder','signal','veil']:group==='fresh'?['stop','press','tracker']:roster.ids;
assert.equal(size,100);
assert.equal(roster.ids.length,16);
const decks = smoke ? 4 : pilot ? 12 : 128;
const seed = 'DiceLab/field-1/' + (smoke ? 'smoke' : pilot ? 'pilot' : group||'evaluation');
const protocol = {ids, oldId, newId, size, decks, seed, group, orientations:2, sha256:{}};
let rival;
if (group) {
  const f=group==='history'?'../../Coach-Holdout/opponents.cjs':'fresh.cjs';
  protocol.sha256[f]=sha256(fs.readFileSync(at(f)));
  if (group==='history') assert.equal(protocol.sha256[f],require('../../Coach-Holdout/freeze.json').hashes['opponents.cjs']);
  protocol.sha256['plan.md']=sha256(fs.readFileSync(at('plan.md')));
  rival=require(at(f));
}
for (const f of ['match.cjs','stats.cjs','audit.py','../../RoundRobin/protocol.json']) {
  protocol.sha256[f] = sha256(fs.readFileSync(at(f)));
}
function load(name, original) {
  const f = '../../../web/' + name + '.js';
  protocol.sha256[f] = sha256(fs.readFileSync(at(f)));
  if (original) assert.equal(protocol.sha256[f],roster.sha256[f.slice(3)],'Frozen player changed: ' + f);
  require(at(f));
}
global.window = global;
for (const f of ['data','engine','table-engine','reader-data','robust','net-coach','coaches','transfer','coach-current']) load(f,true);
const v2 = CoachLab;
assert.deepEqual([...LAB.models,...v2.list].map(x=>x.id).sort(),roster.ids.slice().sort());
if (!smoke) for (const f of ['peak-tables','peak']) load(f,false);
const candidate = CoachLab;
assert(candidate.list.some(x=>x.id===newId));
assert.equal(v2.start(oldId,v2.fresh()).revision,2);
const {summarise} = require('./stats.cjs');

// Deal by seat, independently for every game, before any policies are called.
// Mirroring reverses the contestants, not the ten dice or random draws.
const random = (...indices) => crypto.createHash('shake256',{outputLength:256}).update([seed,...indices].join('/')).digest();
function deal(i) {
  const start = random(i)[0] & 1;
  return Array.from({length:size},(_,g)=>{
    const bytes = random(i,g);
    const dice = [];
    for (let j=0;j<60 && dice.length<10;j++) if (bytes[j]<252) dice.push(1+bytes[j]%6);
    assert.equal(dice.length,10);
    const hands = [dice.slice(0,5).sort(),dice.slice(5).sort()];
    return {hands,bytes,baseSeat:(start+g)&1};
  });
}
const rounds = Array.from({length:decks},(_,i)=>deal(i));
const count = () => [0,0,0,0];
// Cache only the unchanging model probabilities. A fresh random draw is used
// on every turn. Adaptive or other coach routines never use this cache.
function staticActor(id) {
  const cache = new Map();
  return function choose(hand,h,u) {
    const cacheable = !args.has('--no-cache') && h.length<=6 && cache.size<40000;
    const key = cacheable ? hand.join('') + '/' + h.join(',') : null;
    let dist = key && cache.get(key);
    if (!dist) {
      const p = Dice.infer(id,hand,h,h.length%2).probs;
      const actions = Dice.legal(h);
      const sum = actions.reduce((z,a)=>z+p[a],0);
      assert(Math.abs(sum-1)<1e-9);
      dist = {p,actions,sum};
      if (key) cache.set(key,dist);
    }
    let r = u * dist.sum;
    for (const a of dist.actions) if ((r-=dist.p[a])<0) return a;
    return dist.actions.at(-1);
  };
}
// Each side owns its own state for exactly one series. No opposing object,
// hidden hand or player ID is passed to either policy, including after settle.
function player(id,api,actor) {
  if (actor) return {start(){}, choose:actor, end(){}};
  const memory = api.fresh();
  let snap, locked;
  return {
    start(g) {
      snap = api.start(id,memory);
      assert.equal(snap.id,id);
      if (id===oldId) {
        assert.equal(snap.games,g);
        if (g===32) locked = snap.policy;
        if (g>=32) assert.equal(snap.policy,locked);
      }
    },
    choose(hand,h,u) { return api.choose(snap,hand.slice(),h.slice(),u); },
    end(seat,h,win) { api.learn(snap,seat,h.slice(),win,memory); }
  };
}
function run(id,api,opp,actor) {
  const digest = crypto.createHash('sha256');
  const raw = [];
  const log = Buffer.allocUnsafe(50*size);
  const results = [];
  let actions=0;
  for (const games of rounds) {
    const series = [];
    for (const orientation of [0,1]) {
      const A = player(id,api,null), B = player(opp,v2,actor);
      const wins = count();
      let offset=0;
      for (let g=0;g<size;g++) {
        const {hands,bytes,baseSeat} = games[g], seat = baseSeat ^ orientation;
        A.start(g);
        B.start(g);
        const h = [];
        for (;;) {
          const k=h.length, turn=k&1;
          const u=bytes.readUInt32LE(60+4*k) / 2**32;
          const action = (turn===seat ? A : B).choose(hands[turn],h,u);
          if (!DiceTable.legal(2,h).includes(action)) throw Error('Illegal action by '+(turn===seat?id:opp));
          log[offset++]=action;
          actions++;
          if (action===0) break;
          h.push(action);
        }
        const result = DiceTable.settle(hands,h);
        const last = h.at(-1), face=(last-1)%6+1;
        const wild = h.every(a=>(a-1)%6!==0);
        const enough = hands.flat().filter(x=>x===face || wild && x===1).length >= Math.ceil(last/6);
        assert.equal(result.winner,(h.length&1)^Number(enough));
        const won = result.winner===seat;
        log[offset++]=Number(won);
        if (won) wins[(g<32?0:2)+seat]++;
        A.end(seat,h,won);
        B.end(1-seat,h,!won);
      }
      digest.update(log.subarray(0,offset));
      if (audit) raw.push(Buffer.from(log.subarray(0,offset)));
      series.push(wins);
    }
    if (id===opp) for (let k=0;k<4;k++) {
      assert.equal(series[0][k]+series[1][k^1], k<2?16:34, 'Mirrored self-play is not complementary');
    }
    results.push(series);
  }
  const traceSHA256=digest.digest('hex');
  if (audit) {
    const name=path.join(audit,id+'_'+opp+'.bin');
    if (!fs.existsSync(name)) fs.writeFileSync(name,Buffer.concat(raw),{flag:'wx'});
    assert.equal(sha256(fs.readFileSync(name)),traceSHA256,name);
  }
  return {traceSHA256,actions,results};
}
const start = Date.now();
const matches = {};
for (const opp of ids) {
  const actor = rival ? (hand,h,u)=>rival(opp,hand.slice(),h.slice(),u) : opp.startsWith('coach-') ? null : staticActor(opp);
  const before = run(oldId,v2,opp,actor);
  const after = run(newId,candidate,opp,actor);
  matches[opp]={before,after};
}
const report = {protocol,matches};
const data = JSON.stringify(report)+'\n';
const scores = summarise(report);
const summary = JSON.stringify({...scores,recordsSHA256:sha256(data)},null,2)+'\n';
console.table(scores.byOpponent.map(({opponent,before,after,gain})=>({
  opponent, old:before.pct.toFixed(2), candidate:after.pct.toFixed(2), delta:gain.pct.toFixed(2)
})));
console.log({decks,seed,elapsedS:(Date.now()-start)/1000,games:scores.totalGames});
console.log(scores.all);
if (smoke || pilot) {
  if (audit) {
    fs.writeFileSync(path.join(audit,'records.json'),data,{flag:'wx'});
    fs.writeFileSync(path.join(audit,'scores.json'),summary,{flag:'wx'});
  }
  console.log('Non-scoring test. No files written.');
} else {
  // Refuse to attribute results to inputs that were edited during the run.
  for (const [f,s] of Object.entries(protocol.sha256)) assert.equal(sha256(fs.readFileSync(at(f))),s,f);
  if(write)fs.mkdirSync(output,{recursive:true});
  for (const [f,bytes] of [['records.json',data],['scores.json',summary]]) {
    const file=path.join(output,f);
    if (write && !fs.existsSync(file)) fs.writeFileSync(file,bytes,{flag:'wx'});
    assert.equal(sha256(fs.readFileSync(file)),sha256(bytes),'Result mismatch: '+file);
  }
  console.log('PASS records, action digests and scores',sha256(data));
}
