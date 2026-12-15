// Replay the old independent panel using its archived deals as development data.
'use strict';
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
const rival=require('../Coach-Blind/opponents.cjs');
global.window=global;
for(const f of ['data','engine','table-engine','reader-data','robust','net-coach','coaches'])require('../../web/'+f+'.js');
require('../Coach-Transfer/transfer.js');
const crypto=require('node:crypto');
const source=zlib.gunzipSync(fs.readFileSync(path.join(__dirname,'../Coach-Blind/runs/coach-read.csv.gz'))).toString().trim().split('\n');
const draw=key=>crypto.createHash('shake256',{outputLength:256}).update('163381421/'+key).digest();
for(const short of ['read','scout']){
  let mem;
  const rows=[source[0]];
  for(const row of source.slice(1)){
    const [style,r,j,who,x,y]=row.split(','),seat=Number(who),i=['echo','pressure','pivot'].indexOf(style);
    const hands=[x,y].map(s=>s.split('').map(Number)),h=[];
    if(+j===0)mem=CoachTransfer.fresh();
    const s=CoachTransfer.start('coach-'+short,mem);
    const bytes=draw([i,r,j].join('/'));
    for(let k=0;;k++){
      const hand=hands[k%2],u=bytes.readUInt32LE(60+4*k)/4294967296;
      const a=k%2===seat?CoachTransfer.choose(s,hand,h,u):rival(style,hand,h,u);
      if(!DiceTable.legal(2,h).includes(a))throw Error('Illegal action');
      if(!a)break;
      h.push(a);
    }
    const win=+(DiceTable.settle(hands,h).winner===seat);
    CoachTransfer.learn(s,seat,h,win,mem);
    rows.push([style,r,j,seat,x,y,win,s.policy,[...h,0].join(' ')].join(','));
  }
  const dest=path.join(__dirname,'runs/retest-'+short+'.csv.gz');
  const raw=Buffer.from(rows.join('\n')+'\n');
  if(fs.existsSync(dest)){
    if(!raw.equals(zlib.gunzipSync(fs.readFileSync(dest))))throw Error('Retest replay mismatch');
  }else fs.writeFileSync(dest,zlib.gzipSync(raw),{flag:'wx'});
  console.log('Retested',short,rows.length-1);
}
