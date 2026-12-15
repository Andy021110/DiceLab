// Validate the independent guided implementation at every private hand,
// opening, and observed first bid, including both seats.
const assert=require('node:assert/strict');
require('./load.cjs');require('../../web/perfect.js');
for(const n of [50,69,15]){
 const details=require('../Ceiling/prob/hands-'+n+'.json'),p=n/100,weights=new Map();
 for(const row of details){
   const x=[...row.hand].map(Number);
   const b=DiceTable.choose(2,x,[],p);
   weights.set(b,(weights.get(b)||0)+row.weight);
 }
 let checks=0;
 for(const row of details){
   const hand=[...row.hand].map(Number);
   const opening=PerfectPractice.solve(p,hand,[]);
   assert.deepEqual([opening.action,opening.best,opening.total],[row.action,row.first,7776]);
   let total=0;
   for(const [b,w] of weights){
     const result=PerfectPractice.solve(p,hand,[b]);
     assert.equal(result.total,w);
     assert.equal(result.action,PeakCoach.known(p,hand,[b]));
     total+=result.best;checks++;
   }
   assert.equal(total,row.second);
 }
 console.log(n,details.length,'all openers and',checks,'all first replies verified.');
}
const x=[1,2,3,4,4],fallback=PerfectPractice.solve(.5,x,[15,17]);
assert.equal(PeakCoach.known(.5,x,[15,17]),null);
assert(DiceTable.legal(2,[15,17]).includes(fallback.action));
console.log('Off-policy example',x,[15,17],fallback);

