// Offline counterfactuals at one completed two-player deal. Calling the
// referee with both hands here must never change what either actor observes.
(() => {
  'use strict';
  const N=512, SEED=20261215;
  // A first bid of 13 leaves at most actions 14…60 and a challenge.
  const STRIDE=48;
  let draws;
  function uniforms(){
    if(draws)return draws;
    // Mulberry32. Generate a rectangle once. Different stopping times must
    // not shift the starting draw of subsequent paired replications.
    let state=SEED;
    draws=Float64Array.from({length:N*STRIDE},()=>{
      state=(state+0x6D2B79F5)>>>0;
      let z=Math.imul(state^(state>>>15),state|1);
      z^=z+Math.imul(z^(z>>>7),z|61);
      return ((z^(z>>>14))>>>0)/4294967296;
    });
    return draws;
  }

  function experiment(g,step,prefix,original){
    const policy=window.Dice,table=window.DiceTable,actor=step%2;
    const cache=new Map(),random=uniforms();
    // Both the model and private hands are immutable within this experiment.
    // Only the public bid history varies across visits to a given seat.
    function choose(h,u){
      const key=h.join(',');
      let node=cache.get(key);
      if(!node){
        const seat=h.length%2;
        const {probs}=policy.infer(g.model,g.hands[seat],h,seat);
        const legal=policy.legal(h);
        const mass=legal.reduce((sum,a)=>sum+probs[a],0);
        node={legal,probs,mass};
        cache.set(key,node);
      }
      let t=u*node.mass;
      for(const a of node.legal){
        t-=node.probs[a];
        if(t<0)return a;
      }
      return node.legal[node.legal.length-1];
    }
    function simulate(action){
      const trials=[];
      let wins=0;
      for(let i=0;i<N;i++){
        const h=prefix.slice();
        let a=action,k=0;
        while(a){
          h.push(a);
          if(k===STRIDE)throw RangeError('非法叫骰轮次');
          a=choose(h,random[i*STRIDE+k++]);
        }
        const {winner}=table.settle(g.hands,h);
        wins+=Number(winner===actor);
        trials.push({actions:h.slice(step).concat(0),winner});
      }
      return {action,wins,winRate:wins/N,trials};
    }
    const A=simulate(original);
    return alternative=>{
      const B=simulate(alternative);
      let both=0;
      for(let i=0;i<N;i++){
        if(A.trials[i].winner===actor&&B.trials[i].winner===actor)both++;
      }
      const onlyA=A.wins-both,onlyB=B.wins-both;
      const neither=N-both-onlyA-onlyB;
      // D in {-1,0,1} compares actor win indicators for a matched pair.
      // sum(D²) counts the discordant pairs. Use sample variance / N.
      const delta=(onlyB-onlyA)/N;
      const se=Math.sqrt(Math.max(0,onlyB+onlyA-N*delta*delta)/(N*(N-1)));
      return {A,B,delta,se,counts:{onlyA,onlyB,both,neither}};
    };
  }

  const escaped=s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
  const pct=x=>(x*100).toFixed(1)+'%';
  const pp=(x,d=1)=>(x*100).toFixed(d);
  const chance=x=>x>0&&x<.0005?'＜0.1%':x<1&&x>.9995?'＞99.9%':pct(x);

  function mount(container,{g,step,icon,label,download}){
    container.replaceChildren();
    if(g.n!==2||!g.done||!Number.isInteger(step)||step<0||step>g.history.length)return;
    const prefix=g.history.slice(0,step),actor=step%2;
    const original=step===g.history.length?0:g.history[step];
    const legal=window.DiceTable.legal(2,prefix);
    if(!legal.includes(original)||legal.length<2)return;
    const {probs}=window.Dice.infer(g.model,g.hands[actor],prefix,actor);
    const options=legal.filter(a=>a!==original).sort((a,b)=>probs[b]-probs[a]||a-b);
    const model=window.LAB.models.find(m=>m.id===g.model);
    const seat=actor?'后手':'先手';
    const who=g.demo?seat:actor===g.seat?'你':'电脑';
    const name=g.demo?seat+'视角':who+'（'+seat+'）';
    const choice=options.map(a=>`<option value="${a}">${escaped(label(a))}</option>`).join('');
    // The select remains mounted on change, preserving native keyboard focus.
    const line=(id,description,control)=>`<div class="br-row br-${id}">
      <div class="br-choice"><i>${id}</i>${description}${control}</div>
      <div class="br-bar" aria-hidden="true"><i></i></div>
      <div class="br-rate"><b></b><small></small></div>
    </div>`;
    const picker=`<label class="ra-filter"><select data-branch="pick" aria-label="选择替代动作">${choice}</select>${icon('down',15)}</label>`;
    container.innerHTML=`<section class="ra-surface br-view" aria-label="分叉模拟">
      <div class="ra-title">
        <h2>分叉模拟 <small>第 ${step+1} 步 · ${name}</small></h2>
        <button type="button" class="ra-link" data-branch="export" title="包含本局双方骰面和模拟轨迹">${icon('download',16)} 导出 JSON</button>
      </div>
      <p class="br-lead">固定本局双方骰面，只改这一步。此后由「${escaped(model?.label||g.model)}」接管双方，比较 ${N} 对模拟中${who}的胜率。</p>
      <div class="br-grid">
        <div class="br-bars">
          ${line('A','原动作',`<strong>${escaped(label(original))}</strong>`)}
          ${line('B','改成',picker)}
          <div class="br-axis" aria-hidden="true"><span>0%</span><span>50%</span><span>100%</span></div>
        </div>
        <div class="br-delta" aria-live="polite" aria-atomic="true"></div>
      </div>
      <div class="br-pairs"></div>
      <div class="br-foot">
        <p>${icon('help',16)}<span>仅供事后复盘。真人后续行动也由模型代替，结果不能当作对局当时的建议。</span></p>
        <button class="ra-link" type="button" data-branch="method" aria-expanded="false">模拟设置与算法 ${icon('down',16)}</button>
      </div>
      <div class="br-method" hidden>
        <div><b>固定条件</b><p>保留前 ${step} 次叫骰和两手骰面，分别指定 A 和 B。以后每步都用同一个冻结模型「${escaped(g.model)}」，只读取行动方自己的手牌、座次和公开记录。开骰立即结算。</p></div>
        <div><b>动作选择</b><p class="br-policy"></p></div>
        <div><b>配对抽样</b><p>种子 ${SEED}，使用 Mulberry32。每对中的 A、B 在后续相同步数使用同一个随机数，按各自合法动作的概率抽样。导出包含双方骰面和逐对行动记录。</p></div>
        <div><b>标准误怎么算</b><p>每对里，赢记 1，输记 0。用 B 减 A，得到 ${N} 个差值。把它们的样本标准差除以 √${N}，即为模拟标准误。它只衡量后续抽样误差，不涵盖换骰面或换对手的影响。</p></div>
      </div>
    </section>`;
    const find=selector=>container.querySelector(selector);
    const select=find('select'),button=find('[data-branch="method"]');
    button.addEventListener('click',()=>{
      const content=find('.br-method');
      content.hidden=!content.hidden;
      button.setAttribute('aria-expanded',String(!content.hidden));
    });
    const compare=experiment(g,step,prefix,original);
    let run;
    function render(){
      const alternative=Number(select.value);
      if(!options.includes(alternative))return;
      run=compare(alternative);
      const {A,B,delta,se,counts:{onlyA,onlyB,both,neither}}=run;
      for(const [id,r] of [['A',A],['B',B]]){
        const row=find('.br-'+id);
        row.querySelector('.br-rate b').textContent=pct(r.winRate);
        row.querySelector('.br-rate small').textContent=`${r.wins} / ${N} 胜`;
        row.querySelector('.br-bar i').style.width=100*r.winRate+'%';
      }
      const summary=find('.br-delta');
      summary.dataset.sign=String(Math.sign(delta));
      summary.innerHTML=`<span>胜率变化 <small>B − A</small></span>
        <strong>${delta>0?'+':''}${pp(delta)} <small>个百分点</small></strong>
        <span>模拟标准误 <b>${pp(se,2)}</b> 个百分点</span>`;
      find('.br-pairs').innerHTML=`<span>只在 A 赢 <b>${onlyA}</b> 对</span><span>只在 B 赢 <b>${onlyB}</b> 对</span><span>都赢 <b>${both}</b> 对</span><span>都输 <b>${neither}</b> 对</span>`+
        (se===0?'<small>这批模拟的差值完全相同。标准误为零，其他结果仍有可能。</small>':'');
      find('.br-policy').textContent=`备选项按模型的选择概率降序排列。模型在这一步选择 A 的概率是 ${chance(probs[original])}，选择 B 的概率是 ${chance(probs[alternative])}。图中胜率则来自指定这个动作后的模拟。`;
    }
    select.addEventListener('change',render);
    render();
    find('[data-branch="export"]').addEventListener('click',()=>{
      const {A,B,delta,se,counts}=run;
      download(`branch-${g.created}-step-${step+1}-b${B.action}`,{
        schema:'dicelab.branch.v1',
        method:'双人固定骰面事后模拟，首个动作强制指定。后续双方共用冻结策略，真人行为由模型代替。结果只适用于本局骰面和该续打策略。',
        game:{created:g.created,model:g.model,hands:g.hands,history:g.history,humanSeat:g.demo?null:g.seat},
        model,step,actorSeat:actor,historyPrefix:prefix,legal,policyProbabilities:probs,
        sampling:{generator:'Mulberry32',seed:SEED,stride:STRIDE,pairs:N,
          convention:'每对共用随机数。第 i 对第 k 次续打取第 i × stride + k 个均匀数，均从 0 编号。按合法动作编号升序做逆累积概率抽样。'},
        conventions:'step 从 0 开始。先手座位 0，后手座位 1。actions 自强制动作起，0 为开骰，其他编号为 (数量 − 1) × 6 + 点数。赢家为座位编号。winRate 从 actorSeat 视角统计，取值 0 到 1。delta 和标准误同为比例单位。',
        A:{...A,actionText:label(A.action)},B:{...B,actionText:label(B.action)},
        paired:{deltaBminusA:delta,monteCarloSE:se,counts}
      });
    });
  }
  window.BranchView=Object.freeze({mount});
})();
