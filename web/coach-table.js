// Coach matches keep their own frozen policy and trace. The ordinary PPO
// evaluation, branch explorer and historical charts never see coach IDs.
window.CoachTable = (()=>{
  'use strict';
  const roles={
    'coach-peak':[1,'持续调整','这局，换个叫法试试。'],
    'coach-guard':[3,'均衡对练','先看手里的底气。'],
    'coach-read':[4,'识别习惯','来，试试你的手气。'],
    'coach-scout':[5,'研究对手','看看你怎么出招。'],
    'coach-net':[2,'神经网络','来，试试新招。']
  };
  const list=()=>window.CoachLab?.list||[];
  const find=id=>list().find(row=>row.id===id)||PerfectPractice.find(id)||BenchRoom.find(id);
  const name=id=>find(id)?.name||'教练';
  const role=id=>roles[id]||BenchRoom.role(id)||[PerfectPractice.find(id)?.face||1,'最优跟练','轮到你时，看教练的建议。'];
  const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const learns=id=>CoachLab.adaptive(id);
  function pick({active,modal,room,icon,reset}){
    const sorted=list().slice().sort(DiceLevels.compare);
    const opts=sorted.map(({id,name:n})=>{
      const current=id===active,tier=DiceLevels.of(id);
      return `<button data-cmd="pick-coach" data-arg="${esc(id)}" aria-pressed="${current}">
        ${room.portrait(role(id)[0])}<span><b>${esc(n)}<em>${tier.name}</em></b></span>
        ${icon(current?'check':'next',17)}</button>`;
    }).join('');
    const clear=(learns(active)||BenchRoom.find(active))&&CoachLab.start(active).games>0?
      `<button data-ct-clear>清除${esc(name(active))}的记忆</button>`:'';
    modal('指定教练',`<p class="small">轮到你时，教练可以用你的骰子做示范。</p>
      <button class="ct-perfect" data-cmd="pick-coach" data-arg="practice-50">跟着最优解打灰狼 ${icon('arrow',16)}</button><div class="ct-roster">${opts}</div>
      <div class="ct-foot"><button data-cmd="models">按难度选择</button>
        <a href="#benchmark">专项陪练</a><a href="#coaches">训练成绩 ${icon('next',14)}</a></div>${clear}`);
    const button=document.querySelector('#modal [data-ct-clear]');
    if(button)button.onclick=()=>{
      modal('重新认识你？',`<div class="rules"><p>${esc(name(active))}会忘记之前对你的观察。已结束的对局仍可回放。</p>
        <div class="ct-foot"><button data-cmd="close">取消</button><button class="ra-button" data-ct-confirm>确认清除</button></div></div>`);
      document.querySelector('#modal [data-ct-confirm]').onclick=()=>reset(active);
    };
  }
  // Only the active player's five dice and public bids are needed.
  function count(hand,history,action){
    const bid=action||history.at(-1), f=(bid-1)%6+1, wild=f!==1&&DiceTable.wild(history);
    const have=hand.filter(x=>x===f||wild&&x===1).length;
    const need=Math.max(0,Math.ceil(bid/6)-have);
    const short=need?`手里 ${have} 个，还差 ${need} 个`:`手里已有 ${have} 个`;
    const full=`${wild?'1 也算 '+f+'，':''}手里有 ${have} 个 ${f}。`+
      (need>5?'对方一共只有 5 颗，肯定凑不齐。':need?`对方至少要有 ${need} 个才能凑够。`:'已经够数了。');
    const context=(action?'':`上家叫了 ${Math.ceil(bid/6)} 个 ${f}。`)+
      (wild&&hand.includes(1)?`这时 1 也算 ${f}。`:'');
    return {short,full,context};
  }
  let quiet=false;
  function guide(el,{coach,hint,hand,history,modal,prepare,icon}){
    const {action,reason}=hint, text=NextMove.text(action), fill=action?'填入叫法':'选中开骰';
    const {short:summary,context}=count(hand,history,action);
    const short=coach.guided?'本局赢面 '+Number((100*hint.best/hint.total).toFixed(2))+'%':summary;
    el.classList.add('nm-host');
    el.dataset.nmState='coach';
    el.dataset.nmAction=String(action);
    function draw(){
      el.classList.toggle('nm-hidden',quiet);
      el.innerHTML=quiet?`<button class="nm-reopen" data-nm="quiet">${icon('bot',16)}看示范</button>`:
        `<div class="nm-card">
          <div class="nm-hd">${icon('bot',16)}<span>${coach.guided?'最优建议':coach.bench?'概率提示':'教练示范'}</span><button data-nm="quiet" aria-label="收起示范">${icon('close',14)}</button></div>
          <button class="nm-main" data-nm="open" aria-label="教练示范${text}，点开看理由"><strong>${text}</strong><span>${short}</span>${icon('arrow',14)}</button>
          <div class="nm-options"><button data-nm="fill" data-action="${action}">${fill}</button>
          <button data-nm="open">看理由${icon('arrow',13)}</button></div></div>`;
    }
    el.onclick=e=>{
      const op=e.target.closest('button')?.dataset.nm;
      if(op==='quiet'){quiet=!quiet;draw();}
      if(op==='fill')prepare(action);
      if(op==='open'){
        modal(coach.guided?'最优建议':coach.bench?'基础概率提示':esc(name(coach.id))+'示范',`<div class="rules ct-explain">
          <h3>${text}</h3><p>${context}${esc(reason)}</p>
          <p class="small">示范只用你能看到的信息。对手看不到你的骰子。填入后，还要由你确认出招。</p>
          <button class="btn primary" data-ct-fill>${fill}${icon('arrow',16)}</button></div>`);
        const dialog=document.querySelector('#modal');
        dialog.querySelector('[data-ct-fill]').onclick=()=>{dialog.close();prepare(action);};
      }
    };
    draw();
  }
  function review({g,h,actor,human,action,badge}){
    const trace=g.coachTrace?.[h.length], id=g.model;
    const prior=(learns(id)||g.coach.bench)?`<p class="lab-hint">开局时 · ${esc(g.coach.stage)}</p>`:'';
    const visible=count(g.hands[actor],h,action);
    let detail='';
    if(human&&Number.isInteger(trace?.action)&&DiceTable.legal(2,h).includes(trace.action)){
      detail=`<div class="ra-title"><h3>${g.coach.guided?'当时的最优建议':g.coach.bench?'当时的概率提示':'当时的示范'}</h3>${badge(trace.action)}</div>
        <p class="lab-hint">${action===trace.action?(g.coach.bench?'你采用了提示的叫法。':'你和教练选了同一招。'):'你选了另一招。'}${count(g.hands[actor],h,trace.action).context}${esc(trace.reason)}</p>`;
    }else if(!human&&Number.isFinite(trace?.prob)){
      const rate=trace.prob<.0005?'不足 0.1%':(100*trace.prob).toFixed(1)+'%';
      detail=`<p class="lab-hint">拿到这手牌，面对相同的叫骰，${esc(name(id))}选这招的概率为 ${rate}。这个数字表示出招频率。</p>`;
    }
    return `<div class="ct-recap">${human&&action===trace?.action?"":"<p class=lab-hint>"+visible.full+"</p>"}${detail}${prior}</div>`;
  }
  return Object.freeze({list,find,name,role,pick,guide,review});
})();
