// Browser inference on the same non-privileged inputs as the PPO actor.
(() => {
  const decoded = new Map();
  const weights = id => {
    if (!decoded.has(id)) {
      const w = id==='coach-net'?window.CoachNetWeights:window.LAB.weights[id];
      if (!w) throw Error('找不到对应模型');
      const model={};
      for(const [name,b64] of Object.entries(w)) {
        const raw = atob(b64);
        model[name] = new Float32Array(Uint8Array.from(raw,v=>v.charCodeAt(0)).buffer);
      }
      decoded.set(id,model);
    }
    return decoded.get(id);
  };
  const isWild = h=>!h.some(a=>a%6===1);
  function legal(h){
    let out=h.length?[0]:[];
    for(let a=h.length?h[h.length-1]+1:13;a<61;a++)out.push(a);
    return out;
  }
  function count(hands,h) {
    const face=(h[h.length-1]-1)%6+1, wild=isWild(h);
    return hands.flat().filter(v=>v===face||v===1&&wild).length;
  }
  function layer(w,key,x,tanh=true){
    const bias=w[key+'.bias'],m=w[key+'.weight'],y=new Float64Array(bias.length);
    for(let j=0,k=0;j<y.length;j++){
      let s=bias[j];
      for(let i=0;i<x.length;i++)s+=m[k++]*x[i];
      y[j]=tanh?Math.tanh(s):s;
    }
    return y;
  }
  function infer(id,hand,h,seat){
    const w=weights(id), history=id==='coach-net'?'full':window.LAB.models.find(t=>t.id===id).history;
    const x=new Float64Array(130), c=new Int32Array(6);
    for(const face of hand)c[face-1]++;
    const wild=isWild(h),last=h[h.length-1]||0;
    function need(a) {
      const f=(a-1)%6;
      return Math.ceil(a/6)-c[f]-(wild&&f!==0?c[0]:0);
    }
    for(let f=0;f<6;f++)x[f]=c[f]/3;
    x[6]=seat;x[7]=+wild;x[8]=last/60;x[9]=last?need(last)/5:0;
    if(last)x[9+last]=1;
    for(const a of h.slice(history==='full'?0:history==='two'?-2:-1))x[69+a]=1;
    const y=layer(w,'head',layer(w,'body.2',layer(w,'body.0',x)),false);
    const probs=Array(61).fill(0),actions=legal(h);
    for(const a of actions)if(a)y[a]+=w.offset[5+need(a)];
    const mx=Math.max(...actions.map(a=>y[a]));
    let z=0;
    for(const a of actions){ probs[a]=Math.exp(y[a]-mx);z+=probs[a]; }
    for(const a of actions)probs[a]/=z;
    return {value:Math.tanh(y[61]),probs};
  }
  window.Dice=Object.freeze({infer,legal,count,isWild});
})();
