// Two-player intervention values under one frozen PPO policy. The only private
// input is the acting player's hand. The 252 other hands are generated here.
// Keep the solver self-contained so the same code runs in an offline worker
// and, with short cooperative slices, without Worker support.
(() => {
  'use strict';
  async function solve(job, report, interrupted) {
    const {hand, history, memory, budgetMs, tolerance} = job;
    const clock = () => performance.now();
    const start = clock();
    let pauseAt = start + 5;
    async function pause() {
      await new Promise(resolve => setTimeout(resolve, 0));
      if (interrupted()) throw new DOMException('Calculation cancelled', 'AbortError');
      pauseAt = clock() + 5;
    }
    const N = 252, D = 128, self = history.length % 2;
    const w = {};
    for (const [name, data] of Object.entries(job.weights)) {
      const str = atob(data), u = new Uint8Array(str.length);
      for (let i=0; i<str.length; i++) u[i] = str.charCodeAt(i);
      w[name] = new Float32Array(u.buffer);
    }
    const a0 = w['body.0.weight'], b0 = w['body.0.bias'];
    const a1 = w['body.2.weight'], b1 = w['body.2.bias'];
    const a2 = w['head.weight'], b2 = w['head.bias'];
    const offset = w.offset;

    // Unordered count vectors have multinomial, not uniform, prior mass.
    const cards = [], logs = new Float64Array(N);
    const counts = [0,0,0,0,0,0], fact = [1,1,2,6,24,120];
    function enumerate(f, remaining, product) {
      if (f === 5) {
        counts[5] = remaining;
        logs[cards.length] = Math.log(120 / (7776 * product * fact[remaining]));
        cards.push(counts.slice());
      } else {
        for (let n=0; n<=remaining; n++) {
          counts[f] = n;
          enumerate(f+1, remaining-n, product*fact[n]);
        }
      }
    }
    enumerate(0, 5, 1);
    const known = [0,0,0,0,0,0];
    for (const f of hand) known[f-1]++;
    cards.push(known); // index N is used only for the acting player
    const need = [[], []], base = [];
    for (let i=0; i<=N; i++) {
      const c = cards[i], vec = new Float64Array(D);
      for (let wild=0; wild<=1; wild++) {
        const needs = new Int8Array(61);
        for (let a=13; a<=60; a++) {
          const f = (a-1)%6;
          needs[a] = Math.ceil(a/6) - c[f] - (wild && f ? c[0] : 0);
        }
        need[wild].push(needs);
      }
      for (let j=0; j<D; j++) {
        let z = b0[j];
        for (let k=0; k<6; k++) z += a0[130*j+k]*(c[k]/3);
        vec[j] = z;
      }
      base.push(vec);
      if (interrupted && !(i%32) && clock() >= pauseAt) await pause();
    }

    // Split the first affine layer into private counts, shared public features
    // and one scalar (the number of matching dice still needed).
    const shared = new Float64Array(D), u = new Float64Array(D), v = new Float64Array(D);
    const probabilities = new Float64Array(61), cache = new Map();
    let inferences = 0, cached = 0;
    function prepare(h, wild, last) {
      const seat = h.length%2;
      let memo = null;
      // The same inputs recur in short-history models. Memoize only within
      // this request. The complete-history tree never repeats a prefix.
      if (memory !== 'full') {
        const prev = memory === 'two' && h.length>=2 ? h[h.length-2] : 0;
        const key = ((2*wild + seat)*61 + prev)*61 + last;
        if (!cache.has(key) && cache.size < 1024) cache.set(key, []);
        memo = cache.get(key) || null;
      }
      const from = memory==='full' ? 0 : Math.max(0,h.length-(memory==='two'?2:1));
      for (let j=0; j<D; j++) {
        const k=j*130;
        let x = seat*a0[k+6] + wild*a0[k+7] + (last/60)*a0[k+8];
        if (last) x += a0[k+9+last];
        for (let n=from; n<h.length; n++) x += a0[k+69+h[n]];
        shared[j] = x;
      }
      return {last, needs:need[wild], memo};
    }
    function dot(mat, k, x) {
      let a=0, b=0, c=0, d=0;
      for (let n=0; n<D; n+=4, k+=4) {
        a += mat[k]*x[n];
        b += mat[k+1]*x[n+1];
        c += mat[k+2]*x[n+2];
        d += mat[k+3]*x[n+3];
      }
      return a+b+c+d;
    }
    function infer(ctx, i) {
      const {last, needs, memo} = ctx;
      if (memo && memo[i]) return memo[i];
      inferences++;
      const x=base[i], req=needs[i], scalar=req[last]/5;
      for (let j=0; j<D; j++) u[j] = Math.tanh(x[j] + shared[j] + scalar*a0[j*130+9]);
      for (let j=0; j<D; j++) v[j] = Math.tanh(b1[j] + dot(a1, j*D, u));
      const save = memo && cached<70000;
      const p = save ? new Float64Array(61) : probabilities;
      const first = last ? last+1 : 13;
      let max = last ? b2[0] + dot(a2, 0, v) : -Infinity;
      p[0] = max;
      for (let a=first; a<=60; a++) {
        const value = b2[a] + dot(a2,a*D,v) + offset[5+req[a]];
        p[a] = value;
        if (value>max) max=value;
      }
      let sum = p[0] = Math.exp(p[0]-max);
      for (let a=first; a<=60; a++) sum += (p[a] = Math.exp(p[a]-max));
      p[0] /= sum;
      for (let a=first; a<=60; a++) p[a] /= sum;
      if (save) { memo[i] = p; cached++; }
      return p;
    }
    const wildOn = h => +(!h.some(a=>a%6===1));
    // Own past bids are conditioned interventions. Only the opposing seat's
    // public actions supply evidence about that seat's hidden count vector.
    for (let t=1-self; t<history.length; t+=2) {
      const h = history.slice(0,t);
      const ctx = prepare(h, wildOn(h), h[t-1]||0);
      for (let i=0; i<N; i++) {
        logs[i] += Math.log(infer(ctx,i)[history[t]]);
        if (interrupted && !(i%32) && clock()>=pauseAt) await pause();
      }
    }
    const shift = Math.max(...logs), posterior = new Float64Array(N);
    let norm = 0;
    for (let i=0; i<N; i++) norm += (posterior[i]=Math.exp(logs[i]-shift));
    for (let i=0; i<N; i++) posterior[i] /= norm;

    // When a challenge occurs, the preceding bidder wins iff the bid holds.
    const holds = [[], []];
    for (let wild=0; wild<=1; wild++) {
      for (let a=13; a<=60; a++) {
        const mask = new Uint8Array(N);
        for (let i=0; i<N; i++) mask[i] = need[wild][N][a]+need[wild][i][a] <= Math.ceil(a/6);
        holds[wild][a] = mask;
      }
    }
    const roots = [], heap = [];
    let nodes = 0, cut = tolerance * .0001;
    const tiny = tolerance * 1e-7;
    function push(node) {
      let i=heap.length;
      while (i>0) {
        const j=(i-1)>>1;
        if (heap[j].mass>=node.mass) break;
        heap[i]=heap[j]; i=j;
      }
      heap[i] = node;
    }
    function pop() {
      const node=heap[0], last=heap.pop();
      if (heap.length) {
        let i=0;
        while (i*2+1 < heap.length) {
          let j=i*2+1;
          if (j+1<heap.length && heap[j+1].mass>heap[j].mass) j++;
          if (heap[j].mass<=last.mass) break;
          heap[i]=heap[j]; i=j;
        }
        heap[i]=last;
      }
      return node;
    }
    // Keep memory bounded even for long, branching first-bid searches. Retain
    // the heavy paths and let the omitted tails remain unresolved in the bounds.
    function trim() {
      const sample = [];
      for (let i=0; i<128; i++) sample.push(heap[Math.floor(i*heap.length/128)].mass);
      sample.sort((a,b)=>a-b);
      cut = sample[50];
      const keep = heap.filter(node=>node.mass>cut);
      heap.length=0;
      for (const node of keep) push(node);
    }
    function child(root,h,wild,a,weights,coeff,mass,opponent) {
      if (mass<=cut) return;
      if (a%6===1) wild = 0;
      if (a===60) {
        const mask = holds[wild][60];
        let win = 0;
        for (let i=0; i<N; i++) if (!!mask[i] === opponent) win += weights[i]*coeff;
        root.won += win; root.lost += mass-win;
        return;
      }
      push({root, h:h.concat(a), wild, weights, coeff, mass, opponent});
    }
    const initialLast = history[history.length-1]||0;
    const initialWild = wildOn(history);
    const pi = infer(prepare(history, initialWild, initialLast), N);
    for (let action=initialLast?0:13; action<=60; action++) {
      if (action && action<=initialLast) continue;
      const root = {action, prob:pi[action], won:0, lost:0};
      roots.push(root);
      if (action) child(root,history,initialWild,action,posterior,1,1,true);
      else {
        const mask=holds[initialWild][initialLast];
        for (let i=0; i<N; i++) if (!mask[i]) root.won+=posterior[i];
        root.lost=1-root.won;
      }
    }

    const clamp = x=>Math.max(0,Math.min(1,x));
    function result(reason) {
      let maxGap = 0;
      const rows = roots.map(({action,prob,won,lost})=>{
        const lo=clamp(won), hi=(action===0 || action===60) ? lo : Math.max(lo,clamp(1-lost));
        maxGap=Math.max(maxGap,hi-lo);
        return {action,prob,lo,hi,win:(lo+hi)*.5};
      });
      const complete = maxGap<=tolerance;
      return {rows, nodes, inferences, maxGap, elapsedMs:Math.round(clock()-start),
              complete, reason:complete?'precision':reason};
    }
    let nextReport = start+90;
    const scratch = new Float64Array(N*61), totals = new Float64Array(61);
    // The largest remaining paths across *all* forced actions are expanded
    // first. Only terminal wins and losses tighten a bound. Skipped branches,
    // skipped hand masses and all unfinished work therefore stay in [lo,hi].
    while (heap.length) {
      const now = clock();
      if (now-start >= budgetMs) return result('time');
      if (heap.length>24000) {trim();continue;}
      if (now>=nextReport) {
        report(result('running'));
        nextReport=now+140;
      }
      if (interrupted && now>=pauseAt) await pause();
      const {root,h,wild,weights,coeff,mass,opponent}=pop();
      if (1-root.won-root.lost<=tolerance) continue;
      nodes++;
      const last = h[h.length-1], ctx = prepare(h,wild,last);
      const mask = holds[wild][last];
      if (opponent) {
        totals.fill(0);
        let won=0, lost=0, rest=null, deferred=0;
        // A full-history policy cannot reuse logits between paths. On such
        // paths process likely hands first, and separately queue the tail.
        // At least one hand is above 0.15% since there are only 252 types.
        const limit = memory==='full' ? mass*.0015 : 0;
        for (let i=0; i<N; i++) {
          const amount = weights[i]*coeff;
          if (amount<=limit || amount<=tiny) {
            if (amount>tiny) {
              if (!rest) rest=new Float64Array(N);
              rest[i]=amount;
              deferred+=amount;
            }
            for (let a=last+1; a<=60; a++) scratch[a*N+i]=0;
            continue;
          }
          const p = infer(ctx,i);
          if (mask[i]) won+=amount*p[0];
          else lost+=amount*p[0];
          for (let a=last+1; a<=60; a++) totals[a]+=(scratch[a*N+i]=amount*p[a]);
          if (interrupted && !(i%32) && clock()>=pauseAt) await pause();
        }
        if (deferred>cut) push({root,h,wild,weights:rest,coeff:1,mass:deferred,opponent});
        root.won+=won; root.lost+=lost;
        for (let a=last+1; a<=60; a++) {
          if (totals[a]<=cut) continue;
          child(root,h,wild,a,scratch.slice(a*N,(a+1)*N),1,totals[a],false);
        }
      } else {
        const p = infer(ctx,N);
        let won=0;
        for (let i=0; i<N; i++) if (!mask[i]) won+=weights[i];
        root.won+=won*p[0];
        root.lost+=(mass-won)*p[0];
        for (let a=last+1; a<=60; a++) child(root,h,wild,a,weights,p[a],mass*p[a],true);
      }
    }
    return result('capacity');
  }


  const workerCode = 'const solve = '+solve.toString()+`;
    onmessage = async function(e) {
      try {
        const value = await solve(e.data, x=>postMessage({progress:x}), null);
        postMessage({value});
      } catch(e) { postMessage({error:String(e.message || e)}); }
    };`;
  function evaluate(options, onProgress) {
    let worker, url, settled = false, finish;
    function release() {
      if (worker) {worker.terminate(); worker=null;}
      if (url) {URL.revokeObjectURL(url); url=null;}
    }
    const promise = new Promise((resolve, reject)=>{
      finish=(error,value)=>{
        if (settled) return;
        settled = true;
        release();
        if (error) reject(error); else resolve(value);
      };
      const {model, hand, history, tolerance=1e-8, budgetMs=3000} = options;
      const info = window.LAB.models.find(m=>m.id===model);
      if (!info || !window.LAB.weights[model]) throw Error('找不到对应模型');
      if (!Array.isArray(hand) || hand.length!==5 ||
          !Array.from(hand).every(f=>Number.isInteger(f)&&f>=1&&f<=6)) throw Error('需要本方的五颗骰子');
      if (!Array.isArray(history) || !Array.from(history).every((a,j)=>
        Number.isInteger(a)&&a>(j?history[j-1]:12)&&a<=60)) throw Error('公开叫骰顺序不合法');
      if (!Number.isFinite(budgetMs) || budgetMs<=0 || !Number.isFinite(tolerance) ||
          tolerance<1e-10 || tolerance>=1) throw Error('计算时限或精度无效');
      const job = {hand:hand.slice(),history:history.slice(),memory:info.history,
                   weights:window.LAB.weights[model],tolerance,budgetMs};
      const progress = value=>{
        if (!settled && onProgress) {
          try { onProgress(value); } catch (e) { finish(e); }
        }
      };
      const local = ()=>{
        release();
        setTimeout(()=>{
          if (!settled) solve(job,progress,()=>settled).then(v=>finish(null,v), finish);
        },0);
      };
      try {
        url=URL.createObjectURL(new Blob([workerCode],{type:'text/javascript'}));
        worker=new Worker(url);
        worker.onmessage=({data})=>{
          if (data.progress) progress(data.progress);
          else if (data.error) finish(Error(data.error));
          else finish(null,data.value);
        };
        worker.onerror=e=>{e.preventDefault();local();};
        worker.postMessage(job);
      } catch { local(); }
    });
    function cancel() {
      if (!settled) finish(new DOMException('Calculation cancelled','AbortError'));
    }
    return {promise,cancel};
  }
  window.MoveValues = Object.freeze({evaluate});
})();

