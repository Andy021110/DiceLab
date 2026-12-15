'use strict';
const fs=require('node:fs'),path=require('node:path'),sha=x=>require('node:crypto').createHash('sha256').update(x).digest('hex');
const read=f=>fs.readFileSync(path.join(__dirname,f));
const data=require('./results.json'),sealed=require('./holdout/summary.json');
if(sha(read('holdout/commitment.json'))!==sealed.commitmentSHA256||sha(read('series.json'))!==data.tapesSHA256)throw Error('Review measurements before export');
const raw=require('./series.json');
for(const [name,hash] of Object.entries(raw.digests))if(sha(read('../../'+name))!==hash)throw Error('Stale measurement '+name);
const wolf=raw.tapes['e-wolf'];
const period=(a,b)=>{
 const wins=wolf.reduce((n,[,s])=>n+[...s.slice(a-1,b)].filter(x=>x&2).length,0);
 return {a,b,wins,total:(b-a+1)*wolf.length};
};
data.diagnostic=[period(1,20),period(21,21),period(21,24),period(25,28)];
const src=['ac.js','bd/bd.js','ef/ef.js'].map(f=>read(f).toString()).join('\n;\n')+'\n';
if(src!==read('../../web/bench-opponents.js').toString())throw Error('Stale browser opponents');
fs.writeFileSync(path.join(__dirname,'../../web/bench-scores.js'),'window.BenchScores='+JSON.stringify({...data,sealed})+';\n');
