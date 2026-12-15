// All four finite-game runs, disk artifacts and same-opponent comparisons.
'use strict';
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const child=require('node:child_process');
const write=process.argv.includes('--write');
const root=process.argv.slice(2).filter(x=>x!=='--write')[0]||'';
const summary={};
for(const key of [15,50,69,'mix']){
  const args=[path.join(__dirname,'ceiling.cjs'),root,key==='mix'?'mix':String(key/100)];
  if(write)args.push('--write');
  child.execFileSync(process.execPath,args);
  const data=JSON.parse(fs.readFileSync(path.join(__dirname,'scores-'+key+'.json')));
  summary[key]=data;
  console.log(key, data.equal, data.validation.verified?'PASS':'FAIL');
}
const exact=summary.mix.equal, announced=['15','50','69'].reduce((n,key)=>n+summary[key].equal.wins,0);
assert.equal(exact.total,2*6**10*3);
assert(announced>=exact.wins);
for(const entry of summary.mix.conditioned){
  const specialized=summary[Math.round(100*entry.threshold)];
  for(const seat of ['first','second'])assert(specialized[seat].wins>=entry[seat].wins);
}
console.log('Identity known',100*announced/exact.total,'%');
console.log('Identity unknown',exact.pct,'%');
console.log('Gap',100*(announced-exact.wins)/exact.total,'percentage points');
