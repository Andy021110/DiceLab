// A recommendation is always one legal action in the original game.
// Only the public history and acting hand cross the evaluator boundary.
(() => {
  'use strict';
  const text = a => a===0 ? '开骰' : '叫 '+Math.ceil(a/6)+' 个 '+((a-1)%6+1);
  const pct = (v,n=2) => v>0 && v<.00005 ? '<0.01%' : v<1&&v>.99995 ? '>99.99%' : (v*100).toFixed(n)+'%';
  const esc = s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
  const modelName = id=>window.LAB.models.find(m=>m.id===id)?.label || id;
  const icons={
    arrow:'M8 5l7 7-7 7', close:'M6 6l12 12M6 18L18 6',
    lamp:'M9 18h6m-5 3h4M9 15c0-2-4-3-4-7a7 7 0 0 1 14 0c0 4-4 5-4 7M9 8q0-2 3-3',
    chart:'M4 4v16h16M8 15v-4m5 4V5m5 10V9',
    down:'M4 16v4h16v-4M12 3v12m-5-5 5 5 5-5',
    tick:'M4 13l5 5L20 6'
  };
  const svg=(k,size=16)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[k]}"/></svg>`;
  const live=new Map(), memo=new Map(), tasks=new Map();
  let sheet=null, quiet=false;

  function clean(){
    for(const [el,s] of live)if(!el.isConnected){
      if(sheet?.s===s)close();
      live.delete(el);
      const job=tasks.get(s.key);
      if(job){
        job.waiters.delete(s);
        if(!job.waiters.size){
          clearTimeout(job.timer);
          job.handle?.cancel();
          tasks.delete(s.key);
        }
      }
    }
  }
  new MutationObserver(clean).observe(document.getElementById('app'),{subtree:true,childList:true});
  function watch(s){
    if(s.multi||s.values||s.error||s.context==='play'&&quiet)return;
    if(memo.has(s.key)){accept(s,memo.get(s.key));return;}
    if(tasks.has(s.key)){tasks.get(s.key).waiters.add(s);return;}
    const j={waiters:new Set([s])};
    tasks.set(s.key,j);
    // Coalesce rapid edits, particularly when dragging the replay slider.
    j.timer=setTimeout(async()=>{
      try{
        j.handle=window.MoveValues.evaluate(s.input);
        const result=await j.handle.promise;
        if(tasks.get(s.key)!==j)return;
        const map=new Map(result.rows.map(r=>[r.action,r]));
        if(map.size!==s.legal.length || !s.legal.every(a=>{
          const r=map.get(a);
          return r && Number.isFinite(r.win) && r.lo>=-1e-8 && r.hi<=1.00000001 &&
            r.lo<=r.win+1e-8 && r.hi>=r.win-1e-8;
        }))throw Error('动作估计数据不完整');
        if(memo.size>=80)memo.delete(memo.keys().next().value);
        memo.set(s.key,result);
        for(const sub of j.waiters)accept(sub,result);
      }catch(err){
        if(err.name!=='AbortError'&&tasks.get(s.key)===j){
          for(const sub of j.waiters){sub.error=true;paint(sub);}
          console.warn('逐招胜率未能计算',err);
        }
      }finally{if(tasks.get(s.key)===j)tasks.delete(s.key);}
    },65);
  }
  function accept(s,data){
    if(!s.el.isConnected||live.get(s.el)!==s)return;
    s.values=data;
    const byId=new Map(data.rows.map(r=>[r.action,r]));
    s.ranked=s.actions.map(r=>({...byId.get(r.action),prob:r.prob})).sort((a,b)=>b.win-a.win||b.prob-a.prob||a.action-b.action);
    const best=s.ranked[0];
    // Only claim a unique leader if all remaining upper bounds are lower.
    s.separated=s.ranked.slice(1).every(r=>best.lo>r.hi);
    s.choice=best.action;
    paint(s);
  }
  const rate=r=>!r?'计算中':r.hi-r.lo>.0001?
    (Math.floor(1e4*r.lo)/100).toFixed(2)+'%–'+(Math.ceil(1e4*r.hi)/100).toFixed(2)+'%':pct(r.win);
  const lead=s=>s.legal.length===1?'唯一可选':s.separated?'预计胜率最高':'胜率范围重叠';
  function mount(el,opt){
    if(!el)return;
    const {model,context,group,actual,humanOpponent}=opt;
    const n=opt.players||2, hand=[...opt.hand], history=[...opt.history];
    const legal=DiceTable.legal(n,history);
    const input={model,hand,history};
    const probs=n===2?Dice.infer(model,hand,history,history.length%2).probs:null;
    const actions=legal.map(action=>({action,prob:probs?.[action]}));
    const top=n===2?actions.reduce((a,b)=>a.prob>=b.prob?a:b).action:DiceTable.choose(n,hand,history,.5);
    const s={el,input,legal,context,group,actual,humanOpponent,actions,top,choice:top,multi:n>2,n,
      key:JSON.stringify([model,hand.slice().sort(),history]),prepare:opt.prepare,sort:'win'};
    el.classList.add('nm-host');
    if(group)el.dataset.nmGroup=group;
    live.set(el,s);
    el.onclick=e=>{
      const btn=e.target.closest('button[data-nm]');
      if(!btn || live.get(el)!==s)return;
      switch(btn.dataset.nm){
        case 'open':open(s);break;
        case 'quiet':quiet=!quiet;paint(s);watch(s);break;
        case 'fill':prepare(s,Number(btn.dataset.action));break;
      }
    };
    paint(s);
    watch(s);
  }
  function paint(s){
    if(!s.el.isConnected||live.get(s.el)!==s)return;
    const {el,choice,top,context,ranked,group}=s;
    const pending=!s.multi&&!s.values&&!s.error;
    const best=ranked?.[0], topProb=s.actions.find(a=>a.action===top)?.prob;
    const label=text(choice);
    const previous=el.querySelector('button:focus')?.dataset.nm;
    el.dataset.nmState=s.multi?'rule':s.error?'policy':pending?'pending':'ready';
    el.dataset.nmAction=String(choice);
    if(context==='play'){
      el.classList.toggle('nm-hidden',quiet);
      const badge=s.multi?'概率打法':pending?'模型常选':s.error?'模型常选':s.separated?'本手建议':'参考招法';
      const status=s.multi?'50% 开骰门槛':pending?'胜率计算中…':s.error?'仅有选择概率':'预计胜率 '+rate(best);
      const extra=pending?'正在比较所有合法动作':s.multi?'看判断依据':s.error?'查看选择概率':'查看每招胜率';
      el.innerHTML=quiet?`<button class="nm-reopen" data-nm="quiet">${svg('lamp')}看建议</button>`:
        `<div class="nm-card">
          <div class="nm-hd">${svg('lamp',16)}<span>${badge}</span><button data-nm="quiet" title="收起建议" aria-label="收起建议">${svg('close',14)}</button></div>
          <button class="nm-main" data-nm="open" title="${extra}" aria-label="${badge} ${label}，${status}，点击查看依据">
            <strong>${label}</strong><span>${esc(status)}</span>${svg('arrow',14)}
          </button>
          <div class="nm-options"><button data-nm="fill" data-action="${choice}" aria-label="${choice?'填入':'选中'}${label}，仍需手动确认">${choice?'填入叫法':'选中开骰'}</button>
          <button data-nm="open">${s.multi?'看依据':'逐招对比'}${svg('arrow',13)}</button></div></div>`;
    }else{
      const heading=best?lead(s):s.error?'暂无胜率':'正在估算';
      const act=best?label:s.error?'可查看选择概率':'逐招胜率';
      const used=ranked?.find(v=>v.action===s.actual);
      const actual=used&&s.actual!==choice?
        `<div class="nm-observed">实战${text(s.actual)} · 预计胜率 ${esc(rate(used))}</div>`:'';
      el.innerHTML=`<div class="nm-note">
        <div class="nm-note-title">${group?`<b>${group}</b>`:''}<span>${heading}</span>
           <button type="button" data-nm="open" aria-label="${group?group+' 组，':''}比较 ${s.legal.length} 个合法动作">${s.legal.length===1?'查看动作':'对比 '+s.legal.length+' 招'}${svg('arrow',14)}</button>
        </div><div class="nm-pick"><strong>${act}</strong><b>${best?esc(rate(best)):''}</b></div>
        <div class="nm-often">模型最常选 <b>${text(top)}</b><span>${esc(pct(topProb))}</span></div>
        ${actual}${s.humanOpponent?'<div class="nm-assume">真人对手的行为未知，胜率按模型对战估算。</div>':''}
      </div>`;
    }
    if(previous)el.querySelector('[data-nm="'+previous+'"]')?.focus({preventScroll:true});
    if(sheet?.s===s)refreshSheet(s);
  }
  function prepare(s,a){
    if(!s.prepare||!s.legal.includes(a)||!s.el.isConnected)return;
    close();
    s.prepare(a);
  }
  function close(){
    if(!sheet)return;
    const d=sheet.el;
    sheet=null;
    if(d.open)d.close();
    d.remove();
  }
  function open(s){
    close();
    const d=document.createElement('dialog');
    d.className='nm-dialog';
    d.setAttribute('aria-labelledby','nm-title');
    const h=s.input.history;
    const actionLine=h.length?'上家'+text(h.at(-1)):'本方先叫';
    const model=s.multi?s.n+' 人桌 · 门槛 50%':s.context==='play'?DiceLevels.of(s.input.model).name+'难度':modelName(s.input.model);
    d.innerHTML=`<div class="nm-header"><div><h2 id="nm-title">${s.multi?'多人叫骰建议':(s.group?s.group+' 组 · ':'')+'下一步怎么走'}</h2>
        <div class="nm-model">${esc(model)}　·　${actionLine}</div></div>
        <button data-close class="nm-x" aria-label="关闭动作分析">${svg('close',20)}</button></div>
      <div class="nm-body">
       <div class="nm-hand"><span>本方手牌</span>${s.input.hand.map(i=>`<b class="${i===1||i===4?'red':''}">${i}</b>`).join('')}<span>${DiceTable.wild(h)?'1 点万能':'1 只算自己'}</span></div>
       <div class="nm-summary"></div>
       <div class="nm-why"></div>
       ${s.multi?'':`<div class="nm-tools"><strong>全部 ${s.legal.length} 招</strong><button data-save>${svg('down',15)}导出 CSV</button></div>
       <div class="nm-scroll" tabindex="0" aria-label="全部动作及预计胜率"><table><thead><tr><th>具体动作</th>
       <th><button data-sortby="win">预计胜率 <span></span></button></th>
       <th><button data-sortby="prob">选择概率 <span></span></button></th>${s.prepare?'<th>预选</th>':''}</tr></thead><tbody></tbody></table></div>`}
       <div class="nm-fine"></div>
      </div>`;
    document.body.appendChild(d);sheet={el:d,s};
    d.addEventListener('cancel',e=>{e.preventDefault();close();});
    d.onclick=e=>{
      const b=e.target.closest('button');
      if(!b){
        const p=d.getBoundingClientRect();
        if(e.target===d&&(e.clientX<p.left||e.clientX>p.right||e.clientY<p.top||e.clientY>p.bottom))close();
        return;
      }
      if(b.hasAttribute('data-close'))close();
      if(b.dataset.preselect)prepare(s,Number(b.dataset.preselect));
      if(b.dataset.sortby){s.sort=b.dataset.sortby;refreshSheet(s);d.querySelector('.nm-scroll').scrollTop=0;}
      if(b.hasAttribute('data-save'))save(s);
      if(b.hasAttribute('data-quiet')){quiet=true;close();paint(s);}
    };
    refreshSheet(s);d.showModal();
  }
  function refreshSheet(s){
    if(sheet?.s!==s)return;
    const d=sheet.el,q=sel=>d.querySelector(sel);
    const focus=d.querySelector(':focus')?.dataset.preselect;
    const pickButton=(a,small=false)=>s.prepare?`<button data-preselect="${a}" aria-label="${a?'填入':'选中'}${text(a)}">${small?(a?'填入':'选中'):(a?'填入叫法':'选中开骰')}</button>`:'';
    const best=s.ranked?.[0], pending=!s.error&&!best;
    const title=s.multi?'概率打法建议':best?lead(s):'模型最常选';
    q('.nm-summary').innerHTML=`<div><small>${title}</small><strong>${text(s.choice)}</strong></div>${best?`<b>${esc(rate(best))}</b>`:''}${pickButton(s.choice)}`;
    const fold=s.prepare?'这里只预选动作，回桌后由你确认。':'';
    const last=s.input.history.at(-1);
    if(s.multi){
      q('.nm-why').textContent= (s.legal.length===1?'已经叫到上限，只能开骰。':s.choice===0?'按你的骰子和未见骰子的分布估计，上家这次叫骰成立的概率低于 50%，建议开骰。':(last?'按骰面估计，上家的叫法至少有 50% 的概率成立。':'第一步必须叫骰。')+'从合法叫法中选择最可能成立的一种。')+'这条建议沿用固定概率打法，没有计算整局胜率。'+fold;
    }else{
      const name=modelName(s.input.model);
      q('.nm-why').textContent=(s.humanOpponent?'对手是真人。以下是假设对手也用同一模型的模拟。':'')+
        '用本方手牌和叫骰记录推算对方可能的骰子。'+(s.context==='play'?'估算时，双方都会沿用当前对手的打法。':'指定一步后，双方按「'+name+'」继续打。')+fold;
      const rows=s.ranked||s.actions;
      let order=best?s.sort:'prob';
      const sorted=order==='win'?rows:[...rows].sort((a,b)=>b.prob-a.prob||a.action-b.action);
      for(const b of d.querySelectorAll('[data-sortby]')){
        b.querySelector('span').textContent=b.dataset.sortby===order?'↓':'↕';
        b.setAttribute('aria-pressed',b.dataset.sortby===order?'true':'false');
        b.disabled=!best&&b.dataset.sortby==='win';
      }
      const bar=(v,label)=>`<div class="nm-bar"><i><b style="width:${100*v}%"></b></i><span>${esc(label)}</span></div>`;
      q('tbody').innerHTML=sorted.map(r=>{
        const a=r.action;
        const tag=[s.actual===a?'实战':'',a===s.top?'常选':''].filter(Boolean).join(' · ');
        return `<tr data-nm-id="${a}" class="${a===s.choice?'nm-first':''}"><th>${text(a)}${tag?'<small>'+tag+'</small>':''}</th>
          <td class="nm-wr">${best?bar(r.win,rate(r)):pending?'计算中':'—'}</td>
          <td>${bar(r.prob,pct(r.prob))}</td>${s.prepare?'<td>'+pickButton(a,true)+'</td>':''}</tr>`;
      }).join('');
      q('[data-save]').disabled=pending;
    }
    const msg=s.multi?'':!best?(pending?'正在逐招计算胜率，暂时按模型选择概率排序。':'未能估计胜率，表中只展示模型选择概率。'):
      '预计胜率是指定动作后最终获胜的概率。选择概率是模型自主选择这招的概率。'+
      (s.separated?'':'前几招的估计范围重叠，无法确定唯一最高值。')+
      (s.ranked.some(r=>r.hi-r.lo>.0001)?'未算完的分支以胜率上下界表示，按中点排序。':'');
    q('.nm-fine').innerHTML=`<span>${msg}</span>${s.prepare?'<button data-quiet>收起建议</button>':''}`;
    if(focus)d.querySelector('[data-preselect="'+focus+'"]')?.focus({preventScroll:true});
  }
  function save(s){
    const input=s.input;
    const data=[['模型','本方骰子','之前的叫骰','动作编号','具体动作','模型选择概率','预计胜率','胜率下界','胜率上界','实际动作','估计条件']];
    const fmt=v=>Number.isFinite(v)?v.toFixed(10):'';
    for(const r of s.ranked||s.actions)data.push([input.model,input.hand.join(' '),input.history.map(text).join(' → '),r.action,text(r.action),fmt(r.prob),fmt(r.win),fmt(r.lo),fmt(r.hi),Number.isInteger(s.actual)?text(s.actual):'','本次行动后双方均使用同一模型']);
    const csv=data.map(row=>row.map(s=>'"'+String(s).replaceAll('"','""')+'"').join(',')).join('\r\n');
    const url=URL.createObjectURL(new Blob(['\ufeff'+csv+'\r\n'],{type:'text/csv;charset=utf-8'}));
    const a=document.createElement('a');
    a.href=url;a.download='DiceLab-moves-'+input.model+'-'+(s.group||s.context)+'-step'+(input.history.length+1)+'.csv';
    a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);
  }
  window.addEventListener('hashchange',close);
  window.NextMove=Object.freeze({mount,text});
})();
