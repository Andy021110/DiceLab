// Trusted local inference only. Inputs are JSON observations, never submissions.
'use strict';
const path=require('node:path'),fs=require('node:fs'),crypto=require('node:crypto');
const readline=require('node:readline');
global.window=global;
const id=process.argv[2], files={};
for(const name of ['data','engine','table-engine','reader-data','robust','net-coach','coaches','transfer','coach-current','peak-tables','peak']){
  const file=path.join(__dirname,'../../web',name+'.js');
  files[name]=crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
  require(file);
}
if(id!=='coach-peak'||!CoachLab.list.some(x=>x.id===id))throw Error('Unknown local coach');
const send=x=>process.stdout.write(JSON.stringify(x)+'\n');
let snap,mem;
send({node:process.version,files,initial:CoachLab.fresh()});
readline.createInterface({input:process.stdin,terminal:false}).on('line',line=>{
  const [op,a,b,c]=JSON.parse(line);
  if(op==='begin'&&!snap){
    mem=a;
    snap=CoachLab.start(id,mem);
    send(snap.policy);
  }else if(op==='move'&&snap){
    send(CoachLab.choose(snap,a,b,c));
  }else if(op==='finish'&&snap){
    CoachLab.learn(snap,a,b,c,mem);
    send(mem);
    snap=mem=null;
  }else throw Error('Unexpected coach request');
});
