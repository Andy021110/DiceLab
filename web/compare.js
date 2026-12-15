// In-browser paired matches. Sampling is isolated from the archived evaluation dataset.
(() => {
  const D=window.Dice;
  const names={'0.15':'信任型 15%','0.5':'概率型 50%','0.69':'怀疑型 69%'};
  const table={};
  for(const p of [1/3,1/6]){
    table[p]=Array.from({length:7},(_,k)=>[1,5,10,10,5,1].reduce((z,b,j)=>z+(j>=k?b*p**j*(1-p)**(5-j):0),0));
  }
  function draw(seed){
    let t=seed|0;
    return ()=>{t=(t+0x6D2B79F5)|0;let r=Math.imul(t^(t>>>15),1|t);
      r^=r+Math.imul(r^(r>>>7),61|r);return ((r^(r>>>14))>>>0)/4294967296;};
  }
  function heuristic(threshold,hand,h) {
    const wild=D.isWild(h);
    function p(a){
      const face=(a-1)%6+1;
      const eff=wild&&face!==1;
      let k=Math.ceil(a/6);
      for (const x of hand) if(x===face||x===1&&eff) k--;
      return table[eff?1/3:1/6][Math.min(6,Math.max(0,k))];
    }
    if(h.length&&p(h[h.length-1])<threshold)return 0;
    let best=0,score=-1;
    for(const a of D.legal(h))if(a&&p(a)>score+1e-12){best=a;score=p(a);}
    return best;
  }
  const policies=new Map();
  function response(id,hand,h){
    if(h.length>1)return 0;
    if(!policies.has(id))policies.set(id,atob(window.LAB.responses[id]));
    const counts=Array(6).fill(0);
    for(const face of hand)counts[face-1]++;
    const code=window.LAB.responses.handCodes.indexOf(counts.join(''));
    return policies.get(id).charCodeAt((h.length?h[0]-12:0)*252+code);
  }
  function game(a,b,hands,u){
    const h=[];
    for(let i=0;i<=48;i++){
      const role=i%2, m=role?b:a, hand=hands[role];
      let action;
      if(m==='response')action=response(role?a:b,hand,h);
      else if(names[m])action=heuristic(Number(m),hand,h);
      else{
        const p=D.infer(m,hand,h,role).probs;
        let r=u[i];
        for(let j=0;j<p.length;j++)if(p[j]>0){action=j;r-=p[j];if(r<0)break;}
      }
      if(!action){
        const winner=D.count(hands,h)>=Math.ceil(h[h.length-1]/6)?1-role:role;
        return {history:h,winner};
      }
      h.push(action);
    }
    throw Error('叫骰序列越界');
  }
  const pct=v=>(v*100).toFixed(2)+'%';
  // Inspect a real paired deal. Only the observer's hand and the public
  // prefix are passed to the same-model hypothetical continuation.
  function trials(target,r){
    target.innerHTML=`<button class="trial-open" type="button" aria-expanded="false" aria-controls="trial-view">逐局看具体动作</button>
      <div id="trial-view" hidden>
        <div class="trial-ctrl">
          <label>第几对 <input type="number" min="1" max="${r.pairs}" value="1" step="1" data-trial-pair></label>
          <label>观察模型的位置<select data-trial-seat><option value="0">先手</option><option value="1">后手</option></select></label>
          <div><button data-delta="-1">上一对</button><button data-delta="1">下一对</button></div>
        </div>
        <div class="trial-caption"></div>
        <div class="trial-line"></div>
        <div class="trial-details"></div>
      </div>`;
    const q=sel=>target.querySelector(sel),pair=q('[data-trial-pair]'),seat=q('[data-trial-seat]');
    const reveal=q('.trial-open'),view=q('#trial-view'),details=q('.trial-details');
    function choose(step){
      const i=Number(pair.value)-1,who=Number(seat.value);
      const deal=r.deals[i], round=deal[who?'snd':'fst'];
      const acts=round.history.concat(0);
      q('.trial-caption').textContent=`第 ${i+1} / ${r.pairs} 对　·　${round.winner===who?'观察模型获胜':'对手获胜'}　·　点蓝色动作查看当时的选择`;
      if(step==null)step=who;
      q('.trial-line').innerHTML=acts.map((a,t)=>{
        const mine=t%2===who;
        const body=`<small>${t+1}　${mine?'观察模型':'对手'}</small>${NextMove.text(a)}`;
        return mine?`<button data-step="${t}" aria-pressed="${t===step}">${body}</button>`:`<span>${body}</span>`;
      }).join('');
      q('[data-delta="-1"]').disabled=!i;
      q('[data-delta="1"]').disabled=i===r.pairs-1;
      details.innerHTML=`<div><b>第 ${step+1} 步　实际${NextMove.text(acts[step])}</b>
        <p>观察模型的骰子　${deal.hands[who].join('　')}</p>
        <p>${r.a===r.b?'双方使用相同模型。':'本局对手为「'+r.labels[1]+'」。'}逐招胜率假设双方都使用「${r.labels[0]}」，只参考这一步之前的公开叫法和观察模型的骰子。</p></div><div class="trial-nm"></div>`;
      NextMove.mount(q('.trial-nm'),{model:r.a,hand:deal.hands[who],history:round.history.slice(0,step),actual:acts[step],context:'trial'});
    }
    reveal.onclick=()=>{
      view.hidden=!view.hidden;
      reveal.setAttribute('aria-expanded',String(!view.hidden));
      if(view.hidden)details.replaceChildren();else choose();
    };
    view.onchange=()=>{
      pair.value=Math.max(1,Math.min(r.pairs,Math.round(Number(pair.value)||1)));
      choose();
    };
    view.onclick=e=>{
      const b=e.target.closest('button');
      if(b?.hasAttribute('data-delta')){
        pair.value=Number(pair.value)+Number(b.dataset.delta);
        choose();
      }else if(b?.hasAttribute('data-step')){
        choose(Number(b.dataset.step));
        q('[data-step="'+b.dataset.step+'"]').focus({preventScroll:true});
      }
    };
  }

  let last=null;
  function mount(target,first,down){
    const opts=window.LAB.models.map(m=>'<option value="'+m.id+'">'+m.label+'</option>').join('');
    target.innerHTML='<details class="panel analytics compare"><summary>自己做一组实验</summary>'+
      '<p class="small">在本机重新掷骰。每组用同一桌骰子打两盘，双方互换座位。可下载本次所有骰面与叫法，结果与归档评测分开保存。</p>'+
      '<form><label>观察模型<select name="a">'+opts+'</select></label>'+
      '<label>对手<select name="b"><option value="response">针对性对手</option>'+Object.entries(names).map(([id,name])=>'<option value="'+id+'">'+name+'</option>').join('')+opts+'</select></label>'+
      '<label>牌局对数<select name="pairs"><option>100</option><option selected>1000</option><option>5000</option><option>10000</option></select></label>'+
      '<label>随机种子<input required name="seed" type="number" min="0" max="4294967295" step="1" value="7129"></label>'+
      '<button type="submit" class="btn primary">开始对战</button></form>'+
      '<div role="status" class="simout"></div><button type="button" class="tool" hidden>下载逐局数据</button><div class="trial-moves"></div></details>';
    const form=target.querySelector('form'),button=form.querySelector('button'),out=target.querySelector('.simout'),save=target.querySelector('.tool');
    const el=form.elements;
    el.a.value=first;
    el.b.value='0.5';
    const explain=document.createElement('p');
    explain.className='small';form.after(explain);
    function choices(){
      const available=!!window.LAB.responses[el.a.value];
      el.b.options[0].disabled=!available;
      if(!available&&el.b.value==='response')el.b.value='0.5';
      explain.textContent=el.b.value==='response'?'这个对手已研究所选模型的策略，只能看自己的骰子。它最多叫一次，若模型再加叫，它必须开。':
          '百分比是开骰门槛。如果按骰面估计上一次叫骰的成立率低于门槛，就开骰。针对性对手仅可用于九个终点模型。';
    }
    choices();form.addEventListener('change',choices);
    let running=false,stopped=false;
    function show(r){
      const {avg,lo,hi,starter,second}=r.results;
      out.innerHTML='<b>'+r.labels[0]+' 对 '+r.labels[1]+'　'+pct(avg)+'</b><span>先手 '+pct(starter)+'，后手 '+pct(second)+'。按牌局对计算的 95% 区间为 '+pct(lo)+' 至 '+pct(hi)+'。共 '+(2*r.pairs).toLocaleString('zh-CN')+' 局，种子 '+r.seed+'。</span>';
      save.hidden=false;
      trials(target.querySelector('.trial-moves'),r);
    }
    if(last)show(last);
    save.onclick=()=>down('local-'+last.seed,last);
    form.onsubmit=async e=>{
      e.preventDefault();
      if(running){stopped=true;return;}
      const a=el.a.value,b=el.b.value,pairs=Number(el.pairs.value),seed=Number(el.seed.value);
      const labels=[el.a.selectedOptions[0].text,el.b.selectedOptions[0].text];
      const random=draw(seed),deals=[];
      running=true;stopped=false;
      target.querySelector('.trial-moves').replaceChildren();
      button.textContent='停止';save.hidden=true;
      for(const control of form.querySelectorAll('select,input'))control.disabled=true;
      const die=()=>{let x;do{x=random()*4294967296;}while(x>=4294967292);return 1+x%6;};
      let f=0,s=0,sq=0,t=performance.now();
      try {
        for(let i=0;i<pairs;i++){
          const hands=[Array.from({length:5},die),Array.from({length:5},die)];
          const fst=game(a,b,hands,Array.from({length:49},random));
          const snd=game(b,a,hands,Array.from({length:49},random));
          deals.push({hands,fst,snd});
          const x=+(fst.winner===0),y=+(snd.winner===1);
          f+=x;s+=y;sq+=((x+y)/2)**2;
          if(performance.now()-t>45){
            out.textContent='已完成 '+(i+1)+' / '+pairs+' 对，当前胜率 '+pct((f+s)/(2*i+2));
            await new Promise(resolve=>setTimeout(resolve,10));
            if(stopped||!target.isConnected){out.textContent='已停止，本次没有计入归档。';return;}
            t=performance.now();
          }
        }
        const avg=(f+s)/(2*pairs),se=Math.sqrt(Math.max(0,sq/pairs-avg**2)/(pairs-1));
        last={a,b,labels,pairs,seed,game:'2x5 cancel',rng:'mulberry32',
          results:{avg,lo:Math.max(0,avg-1.96*se),hi:Math.min(1,avg+1.96*se),starter:f/pairs,second:s/pairs},
          note:'fst 为观察模型先手，snd 为后手。winner 0 表示先手，1 表示后手。history 记录开之前的叫法，编号为 (数量−1)×6+点数。',deals};
        show(last);
      } finally {
        for(const control of form.querySelectorAll('select,input'))control.disabled=false;
        button.textContent='开始对战';running=false;
      }
    };
  }
  window.DiceCompare={mount};
})();
