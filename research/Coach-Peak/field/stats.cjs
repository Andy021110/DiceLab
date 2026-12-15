// Counts live at results[deck][orientation][phase * 2 + seat].
// The two orientations share every die. Keep each deck intact for inference.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
const sum = xs => xs.reduce((a,b)=>a+b,0);
const round = x => Math.round(x*1e6)/1e6;
function summarise({protocol,matches}) {
  const {ids,decks,size,orientations,oldId,newId} = protocol;
  const t = {4:3.182447,12:2.200985,128:1.97882}[decks];
  assert(t && size===100 && orientations===2 && [16,5,3].includes(ids.length));
  const games = [16,16,34,34];
  assert.deepEqual(Object.keys(matches),ids);
  let totalActions=0;
  for (const id of ids) for (const version of ['before','after']) {
    const {results,actions}=matches[id][version];
    assert.equal(results.length,decks);
    assert(actions>=2*decks*size*orientations && actions<=49*decks*size*orientations);
    totalActions += actions;
    for (const series of results) {
      assert.equal(series.length,2);
      for (const row of series) {
        assert.equal(row.length,4);
        row.forEach((n,j)=>assert(Number.isInteger(n) && n>=0 && n<=games[j]));
      }
      if (id===(version==='before'?oldId:newId)) {
        for (let j=0;j<4;j++) assert.equal(series[0][j]+series[1][j^1],games[j]);
      }
    }
  }
  function estimate(vals,base) {
    const avg = 100*sum(vals)/(decks*base);
    const half = t*Math.sqrt(sum(vals.map(n=>(100*n/base-avg)**2))/(decks*(decks-1)));
    return {pct:round(avg),lo:round(avg-half),hi:round(avg+half)};
  }
  const cells=[0,1,2,3];
  function compare(players,indices=cells) {
    const base = players.length*orientations*sum(indices.map(k=>games[k]));
    const wins = version => Array.from({length:decks},(_,d)=>sum(players.map(id=>
      sum(matches[id][version].results[d].map(row=>sum(indices.map(k=>row[k]))))
    )));
    const a=wins('before'), b=wins('after');
    return {
      gamesPerPlayer:base*decks,
      before:{wins:sum(a),...estimate(a,base)},
      after:{wins:sum(b),...estimate(b,base)},
      gain:estimate(b.map((x,i)=>x-a[i]),base)
    };
  }
  const all=compare(ids);
  const byOpponent=ids.map(opponent=>({opponent,...compare([opponent]),
    first32:compare([opponent],[0,1]),last68:compare([opponent],[2,3])}));
  const mirror=byOpponent.find(row=>row.opponent===oldId);
  if (mirror) {
    assert.equal(mirror.before.pct,50);
    assert.equal(mirror.before.lo,50);
  }
  return {totalGames:2*all.gamesPerPlayer,totalActions,all,
    ...(mirror?{withoutScout:compare(ids.filter(id=>id!==oldId))}:{}),
    first32:compare(ids,[0,1]),last68:compare(ids,[2,3]),
    opening:compare(ids,[0,2]),replying:compare(ids,[1,3]),
    byOpponent};
}
module.exports = {summarise};
if (require.main===module) {
  const dir=process.argv[2]||'';
  assert(['','fresh','history'].includes(dir));
  const bytes = fs.readFileSync(path.resolve(__dirname,dir,'records.json'));
  const report = JSON.parse(bytes);
  const scores = summarise(report);
  const recordsSHA256 = crypto.createHash('sha256').update(bytes).digest('hex');
  assert.deepEqual({...scores,recordsSHA256},require(path.resolve(__dirname,dir,'scores.json')));
  console.log('PASS',scores.totalGames,'games',scores.totalActions,'actions',scores.all);
}
