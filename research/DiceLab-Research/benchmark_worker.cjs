// Local, built-in public development opponents only. No submission code here.
'use strict';
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
global.window=global;
const files={};
for(const name of ['../../web/table-engine.js','../Benchmark/ac.js','../Benchmark/bd/bd.js','../Benchmark/ef/ef.js']){
  const file=path.join(__dirname,name);
  files[name]=crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
  require(file);
}
const pool=[...BenchAC,...BenchBD,...BenchEF].sort((a,b)=>a.group.localeCompare(b.group));
const id=process.argv[2];
if(id==='--list'){
  const desc=Object.fromEntries(pool.map(b=>[b.id,b.group+' · '+b.name+' · '+b.description]));
  process.stdout.write(JSON.stringify(desc,null,2)+'\n');
}else{
  const bot=pool.find(row=>row.id===id);
  if(!bot)throw Error('Unknown development opponent');
  const send=x=>process.stdout.write(JSON.stringify(x)+'\n');
  let m=null;
  send({node:process.version,files,initial:bot.create()});
  require('node:readline').createInterface({input:process.stdin,terminal:false}).on('line',line=>{
    const [op,a,b,c]=JSON.parse(line);
    if(op==='begin'&&!m){
      m=a;
      if(!Number.isInteger(m.games)||m.games<0||m.games>=64)throw Error('Invalid series');
      send(m.games);
    }else if(op==='move'&&m){
      send(bot.move(m,a,b,c));
    }else if(op==='finish'&&m){
      const before=m.games;
      bot.learn(m,a,b,c);
      if(m.games!==before+1)throw Error('Invalid update');
      send(m);m=null;
    }else throw Error('Unexpected benchmark request');
  });
}
