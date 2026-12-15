/* Recorded decisions. Each snapshot is the position before the highlighted action. */
(()=>{
  'use strict';
  const pct=x=>(x*100).toFixed(2)+'%';
  const chance=x=>x>0&&x<.00005?'&lt;0.01%':x<1&&x>.99995?'&gt;99.99%':pct(x);
  let trackObserver;
  function followStep(rail){
    trackObserver?.disconnect();
    const center=()=>{
      const target=rail.querySelector('[aria-pressed=true]');
      rail.scrollLeft=target.offsetLeft+(target.offsetWidth-rail.clientWidth)/2;
    };
    center();
    if(window.ResizeObserver){
      trackObserver=new ResizeObserver((_,observer)=>{
        if(rail.isConnected)center();
        else observer.disconnect();
      });
      trackObserver.observe(rail);
    }
  }

  // Explanatory statistics only. DiceTable.choose remains the source of the
  // multiplayer action. The calculation uses no private hand except the actor's.
  function support(n,hand,h,bid){
    const f=(bid-1)%6+1,extra=f!==1&&DiceTable.wild(h);
    const have=hand.filter(v=>v===f||extra&&v===1).length;
    const need=Math.max(0,Math.ceil(bid/6)-have),unseen=5*(n-1);
    if(need===0||need>unseen)return {have,need,prob:Number(need===0)};
    const p=extra?2/6:1/6;
    const tail=new Float64Array(need+1);
    tail[0]=1;
    for(let i=0;i<unseen;i++){
      for(let k=Math.min(i+1,need);k>0;k--)tail[k]=tail[k-1]*p+tail[k]*(1-p);
    }
    return {have,need,prob:tail[need]};
  }

  function render(c){
    const {app,g,step,view,games,icon,handLabel,room,modelName,label,die,diceRow,slot,bidIcon,threshold,odds,go,selectGame,inspectHand}=c;
    const acts=[...g.history,0],end=step===acts.length,at=Math.min(step,acts.length-1),actor=at%g.n;
    const h=g.history.slice(0,step),a=h.at(-1),action=acts[at],dual=g.n===2,human=!g.demo&&actor===g.seat;
    const name=p=>handLabel(g,p);
    const move=v=>v?'叫 '+label(v):'开骰';
    const subject=p=>name(p)+(g.demo?' ':'');
    const badge=v=>`<span class="rv-stamp">${v?die((v-1)%6+1):icon('flag',17)}${move(v)}</span>`;
    const text=row=>row.example!=null?'自战样例 #'+row.example:((row.demo?'模拟':row.coach?CoachTable.name(row.model)+'对练':row.n+' 人桌')+' · '+new Date(row.created).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}));
    const select=(id,title,rows,val)=>`<label class="ra-filter"><select id="${id}" aria-label="${title}">${rows.map(([v,l])=>`<option value="${v}" ${String(v)===String(val)?'selected':''}>${l}</option>`).join('')}</select>${icon('down',14)}</label>`;
    const viewRows=[['moving','跟随行动方'],['both','全桌明牌'],...g.hands.map((_,p)=>[p,name(p)+'的视角'])];
    const visible=p=>end||view==='both'||(view==='moving'?p===actor:Number(view)===p);
    const actorVisible=visible(actor);
    const tableRows=g.hands.map((hand,p)=>{
      const selected=!end&&p===actor;
      return `<div class="rv-seat ${selected?'rv-current':''}"><div class="rv-label">${room.faceOf(g,p)}<div><b>${name(p)}</b><small>${end?g.rewards[p]===1?'胜出':g.rewards[p]===-1?'落败':'未参与':selected?move(action):p===0?'先手':'等待'}</small></div></div>
      ${visible(p)?diceRow(g,p,false,end):'<div class="rv-unknown" aria-label="骰子不可见">'+Array.from({length:5},()=>die(0)).join('')+'</div>'}</div>`;
    });
    const situation=end?`<strong>${c.resultTitle(g)}</strong><span>${c.resultText(g)}</span>`:a?`<span>上一步 · ${name((step-1)%g.n)} 叫了</span>${bidIcon(a)}`:'<strong>准备首叫</strong><span>至少 '+(g.n+1)+' 个起叫</span>';
    const diagram=`<div class="rv-board replaying ${dual?'pair':'group'}">
        <div class="rv-board-top"><span>${g.n} 人桌　·　${g.coach?CoachTable.name(g.model)+'教练':dual?modelName(g.model):'固定概率策略'}</span><span>${die(1)} ${DiceTable.wild(h)?'万能':'仅算 1'}</span></div>
        <div class="rv-layout">${dual?tableRows[1]:'<div class="rv-many">'+tableRows.join('')+'</div>'}
         <div class="rv-state">${situation}</div>${dual?tableRows[0]:''}</div></div>`;
    const clickStep=(l,s)=>`<button class="ra-button" aria-label="${l}" data-cmd="${s}" ${(s==='prev'?!step:end)?'disabled':''}>${icon(s,17)}${l}</button>`;
    const trail=`<div class="rv-track"><div class="rv-slider">${clickStep('上一步','prev')}
        <input type="range" min="0" max="${acts.length}" step="1" value="${step}" id="progress" aria-label="回放位置" aria-valuetext="${end?'结算':'第 '+(step+1)+' 步，'+name(actor)+' '+move(action)}">${clickStep('下一步','next')}</div>
        <div class="rv-moves">${acts.map((v,i)=>`<button data-cmd="step" data-arg="${i}" aria-pressed="${i===step}"><span>${i+1}　${name(i%g.n)}</span><b>${move(v)}</b></button>`).join('')}
        <button data-cmd="step" data-arg="${acts.length}" aria-pressed="${end}">${icon('flag',17)}<b>结算</b></button></div></div>`;
    function totals(){
      const f=(a-1)%6+1;
      return `<div class="ra-title"><h2>结算明细</h2><b>实际 ${g.count} 个 ${f}</b></div><p class="lab-hint">${subject(g.bidder)}${move(a)}，${subject(g.caller)}开骰。${g.count>=Math.ceil(a/6)?'叫骰成立':'叫骰不成立'}，${subject(g.winner)}获胜。高亮的骰子计入总数。</p>
        <div class="totals">${g.hands.map((hand,p)=>`<div><b>${name(p)}</b><span>${hand.filter(v=>v===f||v===1&&DiceTable.wild(h)).length} 颗命中</span><strong>${['−1','0','+1'][g.rewards[p]+1]} 分</strong></div>`).join('')}</div>
        <button class="ra-link" data-cmd="step" data-arg="${at}">${icon('replay',16)}回到最后一次决定</button>`;
    }
    function fixedPolicy(){
      const hand=g.hands[actor];
      const legal=DiceTable.legal(g.n,h);
      const limit=p=>p===g.seat ? .5 : threshold(slot(g,p));
      const cutoff=limit(actor),asPct=x=>Math.round(100*x)+'%';
      const proposed=DiceTable.choose(g.n,hand,h,cutoff);
      const last=a&&support(g.n,hand,h,a);
      const next=proposed&&support(g.n,hand,h,proposed);
      let reason;
      if(!a)reason=`首轮至少叫 ${g.n+1} 个，不能开骰。`;
      else if(legal.length===1)reason=`上家已叫到上限 ${label(a)}，只能开骰。`;
      else reason=`上家叫的 ${label(a)} 有 ${chance(last.prob)} 的概率成立，${proposed?'达到':'低于'} ${asPct(cutoff)} 的开骰门槛。`;
      if(proposed)reason+=`在 ${legal.filter(Boolean).length} 种合法叫法中，${label(proposed)} 的成立概率最高。`;
      const detail=next||last,bid=proposed||a;
      const why=detail.need
        ?`其余 ${5*(g.n-1)} 颗骰子至少还需 ${detail.need} 颗符合。`
        :'只看本席手牌就已足够。';
      const players=g.hands.map((_,p)=>`<div class="ev-bar ${p===actor?'rv-acting':''}">
        <span>${name(p)}</span><i><b style="width:${asPct(limit(p))}"></b></i>
        <strong>${asPct(limit(p))}${p===g.seat?' 参考':''}</strong></div>`).join('');
      return `<div class="rv-rule" data-reference="${proposed}">
        <div class="ra-title"><h3>${human?'参考动作 · 50% 门槛':'按本席固定策略'}</h3>${badge(proposed)}</div>
        <p>${reason}</p>
        <div class="rv-evidence"><span>${label(bid)} 成立的概率</span><b>${chance(detail.prob)}</b></div>
        <p>本席手牌可计入 ${detail.have} 颗。${why}</p></div>
        <div class="rv-protocol"><h3>各席开骰门槛</h3>${players}</div>
        <p class="rv-value">真人席位只用 50% 门槛作对照。电脑按固定规则行动，成立概率相同时先选数量较少、再选点数较小的叫法。</p>
        <p class="rv-value">计算时只看本席手牌和万能规则，假设其余骰子独立且公平。成立概率衡量全桌骰子是否够数，无法据此判断最终胜率。</p>`;
    }
    function reasoning(){
      const top=`<div class="ra-title rv-record"><h2>${subject(actor)}的实际选择</h2>${badge(action)}</div>`;
      if(!actorVisible)return top+`<p class="lab-hint">此视角隐藏了行动方的手牌。切换到行动方视角，可查看当时的手牌和分析。</p><button class="ra-button" data-watch>跟随行动方</button>`;
      if(!dual)return top+fixedPolicy();
      if(g.coach)return top+CoachTable.review({g,h,actor,human,action,badge});
      const {probs,value}=Dice.infer(g.model,g.hands[actor],h,actor);
      const legal=Dice.legal(h).sort((u,v)=>probs[v]-probs[u]);
      const front=legal.slice(0,4);
      if(!front.includes(action))front.push(action);
      if(h.length&&!front.includes(0))front.push(0);
      const bar=v=>`<div class="rv-bar ${v===action?'actual':''}" data-move="${v}"><span>${move(v)}</span><i><b style="width:${pct(probs[v])}"></b></i><strong>${probs[v]>0&&probs[v]<.00005?'&lt;0.01%':pct(probs[v])}</strong></div>`;
      const rest=legal.filter(v=>!front.includes(v));
      return top+`<div class="rv-next"></div>
        <div class="rv-probs"><div class="rv-caption">模型选择概率${human?' · 仅供对照':''}<span>${legal.length} 个合法动作</span></div>
        ${front.map(bar).join('')}${rest.length?`<details class="rv-rest"><summary>查看其余 ${rest.length} 个动作</summary>${rest.map(bar).join('')}</details>`:''}</div>
        <div class="rv-value">${human?'蓝色标出你的实际选择。百分比表示模型在同一局面下选中该动作的概率。':'蓝色标出本局的实际选择。模型按这些概率抽取动作，因此也会选中较少见的叫法。'}
          <span>模型估计行动前的净得分为 <b>${value>=0?'+':''}${value.toFixed(3)}</b>，范围 −1 至 +1。</span></div>
        ${step?odds(g,step):'<div class="rv-value">首轮至少叫 3 个，不能开骰。下一步起可查看立即开骰的胜率。</div>'}
        <button class="ra-link" data-probe>${icon('lens',18)}带这一步去策略观察台 ${icon('arrow',16)}</button>`;
    }
    const examples=games.filter(t=>t.example!=null);
    const sample=examples.length===2?`<section class="rv-examples ${g.example?'is-sample':''}"><div>
      <strong>首叫不同，后手会开骰吗？</strong><p>两局后手的手牌相同，第 2、3 步依次叫 4 个 5、4 个 6。切换样例，比较第 4 步。</p></div>
      <div class="ra-tabs">${examples.map((e,j)=>`<button data-example="${j}" aria-pressed="${e===g&&step===3}">首叫 ${label(e.history[0])}</button>`).join('')}</div></section>`:'';
    app.innerHTML=`<div class="rv">
      <div class="research-banner"><div><h1>逐步回放</h1><p>${g.example?'本局全部叫骰 · 17　/　自战归档，按行动前的可见信息重算。':'最近 50 局保存在此浏览器，可用方向键逐步查看。'}</p></div>
      <div class="ra-tools">${select('game-id','对局记录',games.map((r,i)=>[i,text(r)]),games.indexOf(g))}
      <button class="ra-button" data-cmd="export">${icon('download',17)}导出本局</button><button class="ra-button solid" data-cmd="demo">${icon('replay',17)}${g.coach?'模拟普通局':'模拟双人局'}</button></div></div>
      ${g.example?sample:''}<div class="rv-duo">
        <section class="ra-surface rv-table"><div class="ra-title rv-h"><h2>${end?'本局结束':`第 ${step+1} 步 <small>/ ${acts.length}</small>`}</h2>${select('view','手牌视角',viewRows,view)}</div>${diagram}${trail}</section>
        <section class="ra-surface rv-guide">${end?totals():reasoning()}</section>
      </div>
      <div id="branch"></div>${g.example?'':sample}
    </div>`;
    followStep(app.querySelector('.rv-moves'));
    app.querySelectorAll('[data-example]').forEach(b=>b.onclick=()=>{selectGame(examples[b.dataset.example],3);scrollTo(0,0);});
    const btn=app.querySelector('[data-probe]');
    if(btn)btn.onclick=()=>inspectHand({model:g.model,hand:g.hands[actor],history:h});
    const watch=app.querySelector('[data-watch]');
    if(watch)watch.onclick=()=>selectGame(g,step);
    if(dual&&!g.coach&&!end&&actorVisible){
      window.NextMove?.mount(app.querySelector('.rv-next'),{
        model:g.model,hand:g.hands[actor],history:h,actual:action,context:'review',
        humanOpponent:!g.demo&&actor!==g.seat
      });
      if(Dice.legal(h).length>1)window.BranchView?.mount(app.querySelector('#branch'),{g,step,label,icon,download:c.download});
    }
  }
  window.ReviewView={render};
})();
