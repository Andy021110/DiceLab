// Exact best response to DiceLab's public probability opponent (no inter-game state).
'use strict';
const path=require('node:path'),fs=require('node:fs'), assert=require('node:assert/strict');
const dir=process.argv[2]?path.resolve(process.argv[2]):
  ['../../../','../../../outputs/DiceLab','../../'].map(p=>path.resolve(__dirname,p))
    .find(p=>fs.existsSync(path.join(p,'web/table-engine.js')));
assert(dir,'Pass the DiceLab root folder as the first argument');
const write=process.argv[4]==='--write';
global.window=global;
require(path.join(dir,'web/table-engine.js'));
const threshold=process.argv[3]==='mix'?'mix':Number(process.argv[3]||'.5');
// Additional thresholds are exported to a separate scratch folder by Coach-Peak.
// Keep the original four reference files and suffixes immutable in that mode.
const custom=process.argv[5]&&path.resolve(process.argv[5]);
assert(custom ? custom!==__dirname&&Number.isFinite(threshold)&&threshold>=0&&threshold<=1
              : ['mix',.15,.5,.69].includes(threshold),'Invalid threshold or output directory');
const levels=threshold==='mix'?[.15,.5,.69]:[threshold];
const T=DiceTable;
const hands=[], weights=[];
const factorial=[1,1,2,6,24,120];
function gen(hand,count){
  if(hand.length===5){hands.push(hand);weights.push(count.reduce((n,c)=>n/factorial[c],120));return;}
  for(let f=hand.at(-1)||1;f<=6;f++){
    count[f]++;gen([...hand,f],count);count[f]--;
  }
}
gen([],Array(7).fill(0));
const n=hands.length, rolls=6**5;
assert(n===252&&weights.reduce((x,y)=>x+y,0)===rolls);
const rivals=levels.flatMap(level=>hands.map((hand,j)=>({level,hand,weight:weights[j]})));
const one=a=>(a-1)%6===0;
const bits=rivals.map((_,i)=>1n<<BigInt(i)),full=(1n<<BigInt(rivals.length))-1n;
const actions=Array(128);
const idx=(a,w)=>a+(w?64:0);
const starter=idx(12,true);
for(let a=12;a<=60;a++)for(let w of [false,true]){
  if(a===12&&!w||w&&one(a))continue;
  const h=a===12?[]:(w||one(a))?[a]:[13,a];
  const splits=new Map();
  for(const [i,{hand,level}] of rivals.entries()){
    const b=T.choose(2,hand,h,level);
    splits.set(b,(splits.get(b)||0n)|bits[i]);
  }
  actions[idx(a,w)]=Array.from(splits);
}
const states=[],visited=Array.from({length:128},()=>new Map());
function node(a,w,s){
  const key=idx(a,w);
  const prev=visited[key].get(s);
  if(prev!==undefined)return prev;
  const choices=[];
  for(let b=a+1;b<=60;b++){
    const v=w&&!one(b);
    let open=0n;
    const children=[];
    for(const [reply,subset] of actions[idx(b,v)]){
      const cut=subset&s;
      if(cut===0n)continue;
      if(!reply)open=cut;
      else children.push(node(reply,v&&!one(reply),cut));
    }
    choices.push({b,v,open,children});
  }
  const id=states.length;
  visited[key].set(s,id);
  states.push({a,w,s,choices});
  if(states.length%10000===0)console.log(states.length);
  return id;
}
const first=node(12,true,full),second=actions[starter].map(([b,s])=>node(b,!one(b),s));
console.log('states:',states.length,'choices:',states.reduce((x,y)=>x+y.choices.length,0));
const memo=new Map();
function subset(mask){
  if(memo.has(mask))return memo.get(mask);
  const members=[],dm={members,mass:0};
  for(let i=0;i<rivals.length;i++)if(bits[i]&mask){
    members.push(i);dm.mass+=rivals[i].weight;
  }
  memo.set(mask,dm);return dm;
}
// For each terminal event count only the opponent rolls that let the bid stand.
// Precompute 6 entries, one for each possible number of matching dice we hold.
const terminal=Array.from({length:128},()=>new Map());
function stands(a,w,mask){
  const key=idx(a,w);
  const stored=terminal[key].get(mask);
  if(stored)return stored;
  const counts=hands.map(h=>h.filter(x=>x===(a-1)%6+1||(w&&x===1)).length);
  const result=Array.from({length:6},(_,j)=>subset(mask).members.reduce((out,k)=>out+(counts[k%n]+j>=Math.ceil(a/6)?rivals[k].weight:0),0));
  const valid=counts.map(c=>result[c]);
  terminal[key].set(mask,valid);
  return valid;
}
for(const st of states){
  const dist=subset(st.s);
  st.chall=st.a===12?Array(n).fill(-1):stands(st.a,st.w,st.s).map(x=>dist.mass-x);
  for(const option of st.choices){
    option.payout=stands(option.b,option.v,option.open);
    assert.equal(dist.mass,subset(option.open).mass+option.children.reduce((sum,j)=>sum+subset(states[j].s).mass,0));
  }
}
// At each information set we maximize a sum over hidden hands, never the reverse.
const policies=[],opening={},totals=[0,0],details=[];
for(let i=0;i<n;i++){
  const policy=new Uint8Array(states.length), value=new Int32Array(states.length);
  for(let k=0;k<states.length;k++){
    const st=states[k];
    let best=st.chall[i];
    for(const option of st.choices){
      let gain=option.payout[i];
      for(const child of option.children){
        assert(child<k); gain+=value[child];
      }
      if(gain>best){best=gain;policy[k]=option.b;}
    }
    assert(best>=0&&best<=subset(st.s).mass);
    value[k]=best;
  }
  policies.push(policy);
  const act=policy[first];
  opening[act]=(opening[act]||0)+weights[i];
  const best=[value[first],second.reduce((sum,k)=>sum+value[k],0)];
  for(const seat of [0,1])totals[seat]+=weights[i]*best[seat];
  details.push({hand:hands[i].join(''),weight:weights[i],action:act,first:best[0],second:best[1]});
}
const fraction=(x,t)=>({wins:x,total:t,pct:100*x/t});
const out={threshold,states:states.length,choices:states.reduce((x,y)=>x+y.choices.length,0),first:fraction(totals[0],rolls**2*levels.length),second:fraction(totals[1],rolls**2*levels.length),equal:fraction(totals[0]+totals[1],2*rolls**2*levels.length),opening};
console.log(JSON.stringify(out,null,2));
// The deployed decision rule needs only one's sorted hand and public bids.
// Extract a compact policy of observable histories reachable under this best response.
const policyTable={}, strategies=new Set();
for(let i=0;i<n;i++){
  const policy=policies[i],d=policyTable[details[i].hand]={};
  function expose(id,h){
    const st=states[id],key=h.join(','),b=policy[id];
    assert.equal(d[key],undefined);
    d[key]=b;
    strategies.add(key);
    if(!b)return;
    const option=st.choices[b-st.a-1];
    for(const j of option.children)expose(j,[...h,b,states[j].a]);
  }
  expose(first,[]);
  for(const st of second)expose(st,[states[st].a]);
}
// Evaluate separately using raw table engine via complete public histories.
const check=[0,0], byLevel=Object.fromEntries(levels.map(t=>[t,[0,0]]));
let actionCount=0;
for(const seat of [0,1]){
  for(let i=0;i<n;i++){
    const me=hands[i],lookup=policyTable[me.join('')];
    let won=0;
    for(const {hand:rival,level,weight} of rivals){
      const h=[];
      while(true){
        const action=h.length%2===seat?lookup[h.join(',')]:T.choose(2,rival,h,level);
        assert(T.legal(2,h).includes(action));
        actionCount++;
        if(action===0)break;
        h.push(action);
      }
      const result=T.settle(seat?[rival,me]:[me,rival],h);
      if(result.winner===seat){won+=weight;byLevel[level][seat]+=weights[i]*weight;}
    }
    assert.equal(won,details[i][seat?'second':'first']);
    check[seat]+=weights[i]*won;
  }
}
assert.deepEqual(check,totals);
out.conditioned=levels.map(t=>{
  const [x,y]=byLevel[t];
  return {threshold:t,first:fraction(x,rolls**2),second:fraction(y,rolls**2),equal:fraction(x+y,2*rolls**2)};
});
const hash=require('node:crypto').createHash('sha256').update(fs.readFileSync(path.join(dir,'web/table-engine.js'))).digest('hex');
out.validation={verified:true,handPairs:n*rivals.length*2,actions:actionCount,historyCount:strategies.size,engineSHA256:hash};
const suffix=levels.length===1?String(Math.round(threshold*100)):'mix';
for(const [name,data] of Object.entries({scores:out,policy:policyTable,hands:details})){
  const f=path.join(custom||__dirname,name+'-'+(custom?String(threshold):suffix)+'.json');
  const raw=JSON.stringify(data,null,name==='policy'?0:2)+'\n';
  if(write)fs.writeFileSync(f,raw);
  else assert(fs.readFileSync(f,'utf8')===raw,'Replay discrepancy: '+f);
}
console.log(out.validation);
