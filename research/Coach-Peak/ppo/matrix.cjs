'use strict';
const fs=require('node:fs'),path=require('node:path');
const {one}=require('../../Coach-Transfer/run.cjs');
const dir=process.argv[2]?path.resolve(process.argv[2]):__dirname;
require(path.join(dir,'ppo.js'));
const {ids,choose}=PeakPPO,peak={choose,learn(){}};
const n=2048,seed0=389281031;
const wins=ids.map(()=>ids.map(()=>0));
for(let k=0;k<ids.length;k++){
  for(let j=0;j<n;j++){
    const seed=(seed0+Math.imul(k*n+j,0x9e3779b9))>>>0;
    for(let i=0;i<ids.length;i++)
      wins[i][k]+=one(seed,ids[k],peak,ids[i],null,j%2);
  }
  console.log(ids[k],wins.map(row=>Math.round(row[k]*1000/n)/10).join(' '));
}
const data={ids,n,seed0,wins},text=JSON.stringify(data,null,2)+'\n';
if(process.argv.includes('--write'))fs.writeFileSync(path.join(dir,'matrix.json'),text);
else if(fs.readFileSync(path.join(dir,'matrix.json'),'utf8')!==text)throw Error('matrix changed');

