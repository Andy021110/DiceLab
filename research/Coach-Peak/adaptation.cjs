'use strict';
// New holdout deal stream, common across versions and scenarios. No prior
// observations between series. One update per independent deal, both seats.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {one}=require('./load.cjs');
const n=512,rounds=128,seed0=0x73f91b42;
const ranges=[[1,4],[5,8],[9,16],[17,32],[33,64],[65,68],[69,72],[73,80],[81,96],[97,128],[1,32],[33,128],[65,128],[1,128]];
const sum=x=>x.reduce((a,b)=>a+b,0);
function stats(x){
 const mean=sum(x)/x.length,err=1.96*Math.sqrt(sum(x.map(y=>(y-mean)**2))/n/(n-1));
 return [+((100*mean).toFixed(6)),+((100*(mean-err)).toFixed(6)),+((100*(mean+err)).toFixed(6))];
}
const report={n,rounds,seed0,scenarios:{}};
for(const [test,id,ref] of [['grey','probability',38],['switch','probability',38],['trust','trust',36],['skeptic','skeptic',40],['guard','coach-guard',43]]){
 const data={},results=report.scenarios[test]={};
 for(const version of ['coach-scout','coach-peak']){
  const rows=[],picks=[];
  for(let s=0;s<n;s++){
   const m=CoachLab.fresh(),row=[],pick=[];
   for(let j=0;j<rounds;j++){
    const seed=(seed0+Math.imul(s*rounds+j,0x9e3779b9))>>>0;
    const opponent=test==='switch'&&j<64?'full-17':id;
    const snap=CoachLab.start(version,m);assert.equal(snap.games,j);
    pick.push(+(snap.policy===ref));
    row.push(one(seed,opponent,CoachLab,snap,m,(j+s)%2));
   }
   rows.push(row);picks.push(pick);
  }
  data[version]={};
  for(const [start,end] of ranges){
   if(test==='switch'&&start<65)continue;
   const value=r=>sum(r.slice(start-1,end))/(end-start+1);
   const window=start+'-'+end,score=data[version][window]=rows.map(value);
   const cell=results[window]??={games:(end-start+1)*n};
   cell[version]={wins:Math.round(sum(score)*(end-start+1)),pct:stats(score)};
   if(version==='coach-peak'){
    cell.deltaPP=stats(score.map((x,i)=>x-data['coach-scout'][window][i]));
    cell.choseSpecialistPct=stats(picks.map(value)).map(v=>Math.max(0,Math.min(100,v)));
   }
  }
 }
 console.log(test,JSON.stringify(results['65-128']));
}
const file=path.join(__dirname,'adaptation.json'),out=JSON.stringify(report,null,2)+'\n';
if(process.argv.includes('--write'))fs.writeFileSync(file,out);
else assert.equal(out,fs.readFileSync(file,'utf8'));

