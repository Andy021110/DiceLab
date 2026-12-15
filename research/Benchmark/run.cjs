'use strict';
const path=require('node:path'),fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const dir=__dirname,web=path.join(dir,'../../web'),cfg=require('./protocol.json');
const write=process.argv.includes('--write'),smoke=process.argv.includes('--smoke');
assert(!(write&&smoke));
const read=file=>fs.readFileSync(file,'utf8');
const hash=x=>crypto.createHash('sha256').update(x).digest('hex');
const root=path.resolve(dir,'../..');
const engines=['data','engine','table-engine','reader-data','robust','net-coach','coaches','transfer','coach-current','peak-tables','peak','bench-engine'];
const sources=['ac.js','bd/bd.js','ef/ef.js'].map(n=>path.join(dir,n)).filter(f=>!smoke||fs.existsSync(f));
const sheet=sources.map(read).join('\n;\n')+'\n';
global.window=global;
for(const name of engines.slice(0,-1))require(path.join(web,name+'.js'));
for(const f of sources)require(f);
require(path.join(web,'bench-engine.js'));
const B=BenchEngine;
const files=[...engines.map(n=>path.join(web,n+'.js')),...sources,__filename,path.join(dir,'protocol.json')];
const digests=Object.fromEntries(files.map(f=>[path.relative(root,f).split(path.sep).join('/'),hash(fs.readFileSync(f))]));
const ids=B.roster.map(t=>t.id);
assert.equal(new Set(ids).size,ids.length);
const groups=[...new Set(B.roster.map(t=>t.group))].sort();
if(!smoke)assert.deepEqual(groups,[...'ABCDEF']);
assert.equal(cfg.rounds,64);
const n=smoke?4:cfg.series;
const raw={schema:cfg.schema,config:cfg,digests,tapes:{}},summary={schema:cfg.schema,config:cfg,groups:{},entries:{}};
const seedPool=new Set();
const stream=(...parts)=>parseInt(hash([cfg.seed,...parts].join('/')).slice(0,8),16);
const audit=process.env.DICE_BENCH_TRACE;
const file=audit?fs.openSync(audit,'w'):null;
for(const key of groups){
 const opponents=B.roster.filter(r=>r.group===key);
 assert.equal(opponents.length,3);
 const exact=cfg.oracleGroups.includes(key),focus=cfg.focus[key],batch=[];
 const scores={};
 for(const rule of opponents){
  assert.match(rule.id,/^[a-f]-[a-z0-9-]+$/);
  assert.equal(Number.isFinite(rule.threshold),exact);
  scores[rule.id]=[];raw.tapes[rule.id]=[];
 }
 for(let j=0;j<n;j++){
   const targets=opponents.slice();
   if(key==='C'){
     const u=B.rng(stream('shuffle',j));
     for(let k=2;k>0;k--){const i=Math.floor(u()*(k+1));[targets[k],targets[i]]=[targets[i],targets[k]];}
   }
   const block=[];
   for(const [slot,r] of targets.entries()){
     const start=stream('public',key,j,slot);
     assert(!seedPool.has(start));seedPool.add(start);
     const s=B.series(r.id,start,[cfg.baseline,cfg.candidate]);
     const tape=s.bits.join('');
     assert.equal(tape.length,64);
     assert.equal(s.rows.filter(x=>x.seat===0).length,32);
     const history=s.rows.map(row=>[row.seat,row.hands,row.old.h,row.current.h,row.oracle?.h??null]);
     if(file!==null)fs.writeSync(file,JSON.stringify([r.id,j,start,history])+'\n');
     raw.tapes[r.id].push([start,tape,hash(JSON.stringify(history))]);
     scores[r.id].push([s.bits]);block.push(s.bits);
   }
   batch.push(block);
 }
 for(const r of opponents){
   const item=summary.entries[r.id]={id:r.id,name:r.name,group:key,description:r.description,
     ...B.summarize(scores[r.id],focus,exact),exampleSeed:raw.tapes[r.id][0][0],exampleBits:raw.tapes[r.id][0][1]};
   if(exact){
     const k=PeakCoach.cutoffs.findIndex(v=>v>=r.threshold);assert(k>=0);
     item.ceiling=PeakCoach.ceilings[k];item.threshold=r.threshold;
   }
 }
 const g=summary.groups[key]={ids:opponents.map(r=>r.id),...B.summarize(batch,focus,exact)};
 console.log(key,g.all.games,'per version',g.all.old,'->',g.all.current,'focus',g.focus.delta,g.focus.gap||'');
}
if(file!==null)fs.closeSync(file);
if(smoke)process.exit(0);
summary.evaluatedGames=2*ids.length*cfg.rounds*n;
summary.referenceGames=cfg.oracleGroups.length*3*cfg.rounds*n;
const rawFile=JSON.stringify(raw)+'\n';
summary.tapesSHA256=hash(rawFile);
const emit=(f,txt)=>{if(write)fs.writeFileSync(f,txt);else if(read(f)!==txt)throw Error('数据与冻结版本不一致 '+f);};
emit(path.join(dir,'series.json'),rawFile);
emit(path.join(dir,'results.json'),JSON.stringify(summary,null,2)+'\n');
emit(path.join(web,'bench-opponents.js'),sheet);
console.log('PASS',summary.evaluatedGames,summary.referenceGames,summary.tapesSHA256);
