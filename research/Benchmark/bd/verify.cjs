// Node 20+. Independent replay checks for the B and D development sets.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const path=require('node:path'),crypto=require('node:crypto');
const source=f=>fs.readFileSync(path.resolve(__dirname,f),'utf8');
global.window=global;
require('../../../web/table-engine.js');
require('./bd.js');
const browser=vm.createContext({window:{}});
vm.runInContext('Math.random=()=>{throw Error("Unseeded draw")}',browser);
vm.runInContext(source('../../../web/table-engine.js'),browser);
vm.runInContext(source('bd.js'),browser);
const other=browser.window.BenchBD;
assert.deepEqual(BenchBD.map(c=>c.group),['B','B','B','D','D','D']);
assert.equal(new Set(BenchBD.map(c=>c.id)).size,6);
const hands=[];
function draw(hand=[]){
  if(hand.length===5){hands.push(Object.freeze(hand));return;}
  for(let v=hand.at(-1)||1;v<=6;v++)draw([...hand,v]);
}
draw();
assert.equal(hands.length,252);
const histories=[[]];
for(let a=13;a<=60;a++){
  histories.push([a]);
  if(a>13)histories.push([13,a]);
  if(a>14)histories.push([14,a]);
  if(a>=16)histories.push([13,14,15,a]);
  if(a>=17)histories.push([14,15,16,a]);
}
histories.push(Array.from({length:48},(_,i)=>i+13));
const tape=crypto.createHash('sha256'),counts={};
const units=[0,.21999999999999997,.22,.9999999999999999];
for(const h of histories){
  Object.freeze(h);
  const legal=new Set(DiceTable.legal(2,h));
  for(const x of hands){
    const reverse=Object.freeze([...x].reverse());
    BenchBD.forEach((c,i)=>{
      for(const games of [31,32]){
        const m=Object.freeze({games});
        const values=[];
        for(const u of c.id==='b-bluff'?units:[.7]){
          const a=c.move(m,x,h,u);
          assert(legal.has(a));
          assert.equal(other[i].move(m,reverse,h,u),a);
          if(c.group==='B')assert.equal(a,c.move(Object.freeze({games:0}),x,h,u));
          if(c.id==='d-steady')assert.equal(a,DiceTable.choose(2,x,h,games<32?.15:.50));
          if(c.id==='d-relax')assert.equal(a,DiceTable.choose(2,x,h,games<32?.69:.15));
          if(c.id==='d-pace'&&h.length)assert.equal(a,DiceTable.choose(2,x,h,.5));
          counts[c.id]=(counts[c.id]||0)+1;
          values.push(a);
        }
        tape.update(Buffer.from(values));
      }
    });
  }
}
const [reserve,skipped,bluff,steady,relax,pace]=BenchBD;
assert.equal(reserve.move({games:0},[2,2,4,4,6],[18],.5),0);
assert.equal(skipped.move({games:0},[2,2,4,4,6],[15],.5),16);
assert.equal(bluff.move({games:0},[1,2,3,4,4],[],.01),13);
assert.equal(bluff.move({games:0},[1,2,3,4,4],[],.22),16);
const changes=hands.filter(x=>pace.move({games:31},x,[],0)!==pace.move({games:32},x,[],0)).length;
assert(changes>0);
// Distinguish the new fixed strategies from previously published heuristic opponents.
// A single disagreement on a common observation is enough to exclude equality.
const historical=require('../../Coach-Holdout/opponents.cjs'),fresh=require('../../Coach-Peak/field/fresh.cjs');
const {styles,act}=require('../../Coach-Transfer/styles.cjs');
const old=[
  ...[0,.0001,.001,.004,.01,.04,.15,.20,.50,.57,.69,1].map(p=>(x,h)=>DiceTable.choose(2,x,h,p)),
  ...['cut','lot','ladder','signal','veil'].map(k=>(x,h,u)=>historical(k,x,h,u)),
  ...['stop','press','tracker'].map(k=>(x,h,u)=>fresh(k,x,h,u)),
  ...Object.keys(styles).map(k=>(x,h,u)=>act(k,x,h,u)),
  (x,h)=>(h.at(-1)||0)<19?19:0
];
for(const c of [reserve,skipped,bluff]){
  const notSame=fn=>[[],[14],[16],[17],[19],[17,18],[13,14,16]].some(h=>
    hands.some(x=>[.01,.5,.99].some(u=>fn(x,h,u)!==c.move({games:0},x,h,u))));
  assert(old.every(notSame));
  for(const alt of [reserve,skipped,bluff])if(c!==alt)assert(notSame((x,h,u)=>alt.move({games:0},x,h,u)));
}
// Every memory is independently advanced, saved and restored at the switch.
let seed=73195831;
const random=()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296);
let games=0,events=0;
for(const c of BenchBD){
  for(const peer of BenchBD){
    const players=[c,peer],mem=players.map(p=>p.create()),start=players.map((p,i)=>p.style(mem[i]));
    assert.notEqual(mem[0],mem[1]);
    for(let j=0;j<64;j++){
      const h=[],hands=players.map(()=>Array.from({length:5},()=>1+Math.floor(random()*6)));
      for(let i=0;i<2;i++){
        const p=players[i],m=mem[i];
        assert.equal(m.games,j);
        assert.equal(p.style(m)!==start[i],p.group==='D'&&j>=32);
      }
      for(;;){
        const i=(h.length+j)%2,seat=h.length%2,u=random();
        const action=players[i].move(mem[i],hands[seat],h,u);
        assert(DiceTable.legal(2,h).includes(action));
        assert.equal(action,players[i].move(JSON.parse(JSON.stringify(mem[i])),hands[seat],h,u));
        events++;
        if(!action)break;
        h.push(action);
      }
      const {winner}=DiceTable.settle(hands,h);
      for(let i=0;i<2;i++){
        const seat=(i+j)%2,p=players[i],clone=structuredClone(mem[i]);
        p.learn(mem[i],seat,h,seat===winner);
        p.learn(clone,seat,h,seat!==winner);
        assert.deepEqual(mem[i],clone);
        if(j===31)mem[i]=JSON.parse(JSON.stringify(clone));
      }
      games++;
    }
  }
}
const report={sourceSHA256:crypto.createHash('sha256').update(source('bd.js')).digest('hex'),
  actionsSHA256:tape.digest('hex'),hands:hands.length,histories:histories.length,counts,
  checked:Object.values(counts).reduce((a,b)=>a+b,0),paceChangedOpenings:changes,
  historicalComparators:old.length,games,events};
const result=JSON.stringify(report,null,2)+'\n';
if(process.argv.includes('--write'))fs.writeFileSync(path.join(__dirname,'checks.json'),result);
else assert.equal(result,source('checks.json'));
process.stdout.write(result);
