// Beginner practice. A saved run includes its own recipe and deal tape.
// Existing match, model weights, and research quotas live outside this view.
(() => {
 'use strict';
 const key='diceLab.practice.v1';
 const esc=s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
 const choices={'full-29':'赤狐','probability':'灰狼','full-17':'赤狐 · 另一种打法','trust':'很少开骰','skeptic':'常开骰'};
 const teachers=window.CoachLab?.list||[], teacher=id=>teachers.find(t=>t.id===id);
 for(const t of teachers)choices[t.id]=t.name+'教练';
 const portrait=op=>teacher(op)?CoachTable.role(op)[0]:op.startsWith('full')?1:op==='probability'?3:op==='trust'?2:op==='skeptic'?4:0;
 const pct=x=>(x*100).toFixed(1).replace(/\.0$/,'')+'%';
 const eng=()=>window.CoachEngine;
 const same=(a,b)=>a.bid===b.bid&&a.only===b.only&&(a.only||a.threshold===b.threshold);
 const title=c=>c.only?'只'+eng().text(c.bid):c.bid?'优先'+eng().text(c.bid):c.threshold===.5?'看骰子再叫':c.threshold>.5?'不够稳就开':'多跟几次';
 const explain=a=>a.only?'只要能'+eng().text(a.bid)+'，就这么叫。对手已经叫到这个数或更高，就开骰。':
   !a.bid&&a.threshold===.5?'先看手里的骰子，挑最可能够数的叫法。如果觉得两人凑够这个数的机会不到一半，就开骰。':eng().describe(a);
 const current=()=>({catalog:[],trials:[],last:0});
 let db,c,root,card,opp='full-29',picked=null,cursor=0,editing=false,persist=true,job=null,trialCount=0,seed=7129;
 const $=s=>root.querySelector(s);
 const find=n=>db.catalog.find(v=>v.id===Number(n));
 const version=a=>db.catalog.find(v=>same(v.card,a));
 const name=op=>choices[op]||'我的第 '+Number(op.slice(2))+' 版';
 const asCard=op=>op.startsWith('v:')?find(op.slice(2)).card:op;
 const link=(el,research)=>{
    const entry=document.createElement('div');
    entry.className='pr-link';
    entry.innerHTML='<a href="#arena"><b>试试我的打法</b>　让电脑替我打 100 局 <span>→</span></a>'+
      '<a href="#benchmark">大师体检</a><a href="#coaches">看教练成绩</a>'+
      '<a href="#rounds">全员循环赛</a><a href="#connect">让 AI 参赛</a>';
    el.querySelector('.research-banner').after(entry);
 };
 function init(){
    if(db)return;
    db=current();
    try{
      const raw=JSON.parse(localStorage.getItem(key)||'null');
      if(raw&&Array.isArray(raw.catalog)&&Array.isArray(raw.trials)){
        raw.catalog.forEach((x,i)=>{if(x.id!==i+1)throw Error();eng().describe(x.card);});
        if(!raw.trials.every(t=>Number.isSafeInteger(t.v)&&raw.catalog[t.v-1]&&typeof t.opp==='string'&&Array.isArray(t.rows)&&t.rows.length===t.games))throw Error();
        db=raw;
      }
    }catch{persist=false;}
    card={...eng().presets.fours};
    if(db.trials.length)load(db.trials[0]);
 }
 function save(){
    try{localStorage.setItem(key,JSON.stringify(db));persist=true;}catch{persist=false;}
 }
 function load(t){
   picked=t;card={...t.card};opp=t.opp;seed=t.seed;editing=false;
   const before=ref(t);
   const i=before&&before.opp===opp?t.rows.findIndex((r,j)=>r.won!==before.rows[j].won):-1;
   cursor=i>=0?i:Math.max(0,t.rows.findIndex(r=>!r.won));
 }
 function ref(t){
   return db.trials.find(x=>x.seq<t.seq&&x.seed===t.seed&&x.games===t.games&&
      ((x.opp===t.opp&&x.v!==t.v)||(x.opp!==t.opp&&x.v===t.v)));
 }
 function linkButton(id,t,css='pr-quiet',more=''){
   return `<button type="button" class="${css}" data-pr="${id}" ${more}>${t}</button>`;
 }
 const b=linkButton;
 const caret=()=>c.icon('next',16);
 function header(){
   return `<div class="pr-header"><div><a href="#play">${c.icon('prev',15)}回牌桌</a><h1>我的打法</h1></div>
    <div class="pr-utils">${db.catalog.length?b('records','我的记录 · '+db.catalog.length+' 版'):''}<a href="#connect" class="pr-join">${c.icon('bot',17)}让 AI 参赛</a></div></div>`;
 }
 function options(){
    const list=Object.entries(choices).concat(db.catalog.map(r=>['v:'+r.id,'第 '+r.id+' 版 · '+title(r.card)]));
    return list.map(([k,v])=>`<option value="${k}" ${opp===k?'selected':''}>${esc(v)}</option>`).join('');
 }
 function describeOpponent(){
    if(teacher(opp))return teacher(opp).desc+(CoachLab.adaptive(opp)?' 试赛从零开始观察，和牌桌记忆分开。':'');
    if(opp==='full-29')return '这只赤狐最爱先叫 3 个 6。试试能不能骗过它。';
    if(opp==='probability')return '它会算骰子够不够。一旦觉得不太可能，就直接开骰。';
    if(opp.startsWith('v:'))return eng().describe(asCard(opp));
    return opp==='full-17'?'同样练过很多局，叫法可能和刚才不同。':opp==='trust'?'很少怀疑你，更常跟着往上叫。':'稍有怀疑就会开骰。';
 }
 function picture(){
    const a=card.bid||17,n=Math.ceil(a/6),f=(a-1)%6+1;
    return `<div class="pr-roll" aria-label="${eng().text(a)}">${Array.from({length:Math.min(n,5)},()=>c.die(f)).join('')}${n>5?'＋'+(n-5):''}</div>`;
 }
 function editor(reason=''){
    const v=version(card);
    const about=card.only&&card.bid===19?'这招是在吓唬对手。叫了 1 之后，1 就只能算自己。':'试赛时电脑只看自己的骰子和双方之前的叫法。';
    const examples=['只叫 4 个 1','稳一点','大胆一点'];
    return `<section class="pr-start">
      <div class="pr-proposal"><div class="pr-recipe">
        <span class="pr-eyebrow">${v?'第 '+v.id+' 版'+(v.frozen?' · 已定稿':''):'试试这个打法'}</span>
        <h2>${title(card)}</h2><p>${explain(card)}</p>
        <div class="pr-tip">${reason||about}</div>
      </div><div class="pr-scene">${picture()}${!card.bid?'<span>示例叫法</span>':''}</div></div>
      <div class="pr-match">
       <div class="pr-vs"><span class="likeness guest-${portrait(opp)}"></span><div><label for="pr-opp">陪练</label>
        <select id="pr-opp" aria-label="换个对手">${options()}</select><p>${describeOpponent()}</p></div></div>
       ${b('run','用这招试 100 局 '+c.icon('arrow',18),'pr-main')}
      </div>
      <div class="pr-pricing">电脑替你打，先手和后手各 50 局。只用本机，不花钱。</div>
    </section>
    <section class="pr-idea"><h2>有自己的想法？</h2><p>用一句话改打法，或者直接选下面的例子。</p>
     <form><input name="idea" aria-label="用一句话描述打法" maxlength="120" autocomplete="off" placeholder="比如，开局先叫 3 个 6"><button type="submit">生成打法</button></form>
     <div class="pr-presets">${examples.map((s,i)=>b('preset',s,'pr-pill','data-preset="'+['fours','steady','bold'][i]+'"')).join('')}${b('preset','看骰子再叫','pr-pill','data-preset="normal"')}</div>
     <div class="pr-local">内置助手能识别几种常见叫法和风格。它会先给你看打法，你决定要不要试。</div></section>
    ${picked?b('back','返回上次成绩'):''}`;
 }
 function explainRow(row,op){
   const last=row.actions.at(-2),f=(last-1)%6+1,q=Math.ceil(last/6);
   const h=row.actions.slice(0,-1),wild=DiceTable.wild(h)&&f!==1;
   const matches=x=>x===f||(wild&&x===1);
   const count=hand=>hand.filter(matches).length;
   const me=row.seat,counter=1-me,challenger=h.length%2===me?'你':op;
   const bidder=h.length%2!==me?'你':op;
   const num=count(row.hands[0])+count(row.hands[1]);
   const total=num>=q;
   const who=total?bidder:challenger;
   const hand=(p,n)=>`<div class="pr-hand"><span>${n}</span><div aria-label="${row.hands[p].join('、')}">${row.hands[p].map(x=>c.die(x,matches(x)?'pr-hit':'')).join('')}</div><b>${count(row.hands[p])} 个</b></div>`;
   return `<div class="pr-sequence">${row.actions.map((a,i)=>`<span class="${i%2===me?'my-go':''}"><small>${i%2===me?'你':op}</small>${eng().text(a)}</span>`).join('')}</div>
      <div class="pr-shown">${hand(me,'你')}${hand(counter,op)}</div>
      <p class="pr-lesson">${wild?'1 也算 '+f+'。':f===1?'这次只数 1。':'之前有人叫过 1，1 只能算自己。'}${bidder}叫了 ${q} 个 ${f}，两手加起来${total?'有':'只有'} <b>${num} 个</b>，${total?'够数':'不够数'}。${who}赢了。</p>`;
 }
 function evidence(t){
   const row=t.rows[cursor],op=name(t.opp);
   const prev=ref(t);
   return `<div class="pr-proof-top"><h2>第 ${cursor+1} 局为什么${row.won?'赢':'输'}？</h2>
     <div>${b('prev','上一局','pr-control',cursor?'':'disabled')}${b('next','下一局','pr-control',cursor+1<t.games?'':'disabled')}</div></div>
     ${explainRow(row,op)}
     ${prev?`<details class="pr-pair"><summary>同一副骰子，上次${prev.rows[cursor].won?'赢':'输'}了</summary><p>第 ${prev.v} 版对${name(prev.opp)}</p>${explainRow(prev.rows[cursor],name(prev.opp))}</details>`:''}
     <div class="pr-more">${b('loss','看一局输的','pr-quiet',t.wins===t.games?'disabled':'')}${b('win','看一局赢的','pr-quiet',t.wins?'':'disabled')}${b('probe',teacher(t.opp)?'教练拿到我的骰子会怎么打？':'换成高手会怎样？','pr-quiet','title="把你的手牌交给训练模型分析第一步"')}</div>`;
 }
 function methodText(t,compared,mirror){
   const flips=compared?'改完后有 '+compared.improved+' 局由输变赢，'+compared.worsened+' 局由赢变输。':'';
   if(t.method==='single-series')return '教练在这 100 局里会学习。每副骰子换座打完才更新，避免提前知道同一副骰子的出招。这里只测了一场，无法估计不同场次的波动。'+flips;
   const note=mirror?'两边都按同一条规则出招。换座只会对调输赢，50% 由赛制决定。':'按每副两局的平均成绩计算，胜率的近似 95% 区间为 '+pct(t.lo)+' 至 '+pct(t.hi)+'。它只反映骰子和对局的随机波动，重复调整打法还需要新牌验证。';
   return note+flips+(compared?'配对胜率差的区间为 '+(compared.lo*100).toFixed(1)+' 到 '+(compared.hi*100).toFixed(1)+' 个百分点。':'');
 }
 function score(){
    const t=picked,prev=ref(t),h=t.habit;
    const mirror=typeof t.opponent==='object'?same(t.card,t.opponent):
      !t.card.bid&&t.card.threshold===({probability:.5,trust:.15,skeptic:.69})[t.opp];
    const other=t.opp==='probability'?'full-29':'probability';
    const change=prev&&prev.opp===t.opp;
    const compared=change?eng().compare(prev,t):null;
    const diff=prev?t.wins-prev.wins:0;
    const tip=prev?`<div class="pr-diff"><div><span>上次 · 第 ${prev.v} 版对${name(prev.opp)}</span><b>${prev.wins} 胜</b></div>
        <div><span>本次 · 第 ${t.v} 版对${name(t.opp)}</span><b>${t.wins} 胜</b></div>
        <strong>同一批骰子，${change?'换打法':'换对手'}后${diff?(diff>0?'多':'少')+'赢了 '+Math.abs(diff)+' 局':'赢的局数一样'}。</strong></div>`:'';
    const insight=prev&&!change?
      `你先叫的 ${h.responses} 局里，${name(prev.opp)}立刻开骰 <b>${prev.habit.challenged} 次</b>，${name(t.opp)}立刻开骰 <b>${h.challenged} 次</b>。`:
      `${name(t.opp)}在你先叫的 ${h.responses} 局里，有 <b>${h.challenged} 局</b>立刻开骰。${h.openings?'轮到它先叫时，最常'+eng().text(h.opening)+'。':''}`;
    const improve=(prev&&!change||t.opp==='probability')&&card.bid!==null;
    const hint=improve?'刚才一直想叫同一个数。换成先看手里的骰子，再决定叫什么。':change?'想知道新打法对其他人也管用吗？换个对手试试。':'同一招，遇到不同的人还管用吗？';
    return `<div class="pr-results"><div class="pr-report">
     <div class="pr-overline">第 ${t.v} 版 · ${title(t.card)}　对　${name(t.opp)}</div>
     <h2 class="pr-wins">100 局赢了 <strong>${t.wins}</strong> 局</h2>
     <div class="pr-meter" role="img" aria-label="赢 ${t.wins} 局，输 ${100-t.wins} 局"><i style="width:${t.wins}%"></i></div>
     <div class="pr-stat"><span>赢 ${t.wins} 局</span>${b('why','看一局怎么打的 ↓','pr-quiet pr-jump')}<span>输 ${100-t.wins} 局</span></div>
     ${tip}
     <p class="pr-observation">${insight}</p>
     <p class="pr-uncertain">${mirror?'你和'+name(t.opp)+'用的是同一种打法。每副骰子换座再打一局，双方各赢一次，所以正好是 50 胜。':'只试了 100 局，换一批骰子可能不同。'}</p>
     <div class="pr-next"><p>${hint}</p>
      ${improve?b('improve','试试「看骰子再叫」 '+caret(),'pr-main'):b('switch','换'+name(other)+'再试 100 局 '+caret(),'pr-main')}
      ${b('table','用这招和'+(teacher(t.opp)?name(t.opp):'赤狐')+'玩一局','pr-minor')}
      <div class="pr-more">${b('edit','自己改打法')}${improve?b('switch','换'+name(other)):b('improve',card.bid!==null?'换个叫法':card.threshold===.5?'试试稳一点':'恢复常规')}${b('save',find(t.v).frozen?'查看定稿':'保存打法')}</div>
     </div></div>
     <section class="pr-proof" tabindex="-1">${evidence(t)}</section></div>
     <details class="pr-math"><summary>查看试赛数据和计算方法</summary>
     <p>这份成绩来自本机练习。每副骰子交换座位再打一局，共 50 对。先手赢 ${t.firstWins} 局，后手赢 ${t.secondWins} 局。再次对照沿用同一组骰子和随机数。${t.opp.startsWith('full')?'陪练为「'+esc(c.modelName(t.opp))+'」。':''}</p>
     <p>${methodText(t,compared,mirror)}</p>
     ${b('raw','下载逐局数据')}${b('fresh','换一批骰子再试')}${b('code','查看策略程序')}</details>`;
 }
 function records(){
    return `<section class="pr-list"><h2>我的记录</h2><p>浏览器会保存最近 50 场试赛。选一场就能看当时的打法和每局输赢。</p>
      ${db.trials.map(t=>`<div class="pr-run"><div><b>第 ${t.v} 版 · ${title(t.card)}${find(t.v).frozen?'　已定稿':''}</b><small>对${name(t.opp)} · ${t.wins} 胜 / ${t.games} 局</small></div>${b('view','回看','pr-minor','data-index="'+t.seq+'"')}</div>`).join('')}
      <div class="pr-more">${b('back','返回')}${b('edit','试个新打法')}</div></section>`;
 }
 function storage(){
    return persist?'':'<p class="pr-error" role="status">浏览器没有保存空间。你仍能试赛，离开前请下载想保留的打法。</p>';
 }
 function show(html,move=true){
    if(!root?.isConnected)return;
    root.innerHTML=header()+storage()+html+'<div class="pr-alert" role="alert"></div><div class="pr-extras"><a href="#coach">再学一局</a><a href="#coaches">看教练成绩</a><a href="#connect">让 AI 参赛</a><a href="#season">看赛季榜</a><a href="#research">自主研究</a></div>';
    if(move)window.scrollTo(0,0);
 }
 function fail(message){
    const el=$('.pr-alert');
    if(!el)return;
    el.textContent=message;
    const field=$('form');
    if(field)field.after(el);
    el.scrollIntoView({block:'nearest'});
 }
 async function trial(){
    if(job)return;
    const owner=root, ctrl=new AbortController();
    job=ctrl;
    const p={...card}, rival=opp,studySeed=seed;
    show(`<div class="pr-running" role="status"><h2>正在和${name(opp)}试赛</h2><progress max="100" value="0"></progress><p>已完成 <span>0</span> / 100 局</p>${b('stop','停止')}</div>`);
    try{
      const out=await eng().duel(p,asCard(rival),{games:100,seed:studySeed,signal:ctrl.signal,onProgress(n){if(!owner.isConnected||job!==ctrl)return;$('progress').value=n;$('.pr-running span').textContent=n;}});
      if(!owner.isConnected||job!==ctrl||ctrl.signal.aborted)return;
      let v=version(p);
      if(!v){v={card:p,id:db.catalog.length+1,frozen:false};db.catalog.push(v);}
      const t={...out,card:p,opp:rival,v:v.id,seq:++db.last};
      db.trials.unshift(t);
      db.trials=db.trials.slice(0,50);
      load(t);save();show(score());
    }catch(e){
      if(owner.isConnected&&job===ctrl){show(editor());fail(ctrl.signal.aborted?'试赛已停止，没有记录未完成的结果。':e.message+' 请重新选择打法。');}
    }finally{if(job===ctrl)job=null;}
 }
 function freezeView(){
   const v=find(picked.v);
   show(`<section class="pr-list"><h2>第 ${v.id} 版 · ${title(v.card)}</h2><p>${explain(v.card)}</p>
    <p>${persist?'已保存在这个浏览器的「我的记录」。':'请下载到本机保存。'}你可以继续修改，改过的打法会另存一版。</p>
    <div class="pr-actions">${b('back','再看成绩','pr-minor')}${b('freeze',v.frozen?'下载定稿':'定稿并下载','pr-main')}</div>
    <p class="pr-local">定稿后，这一版的规则就锁定了。把下载的文件交给本机联赛，可以挑战其他选手。</p>
    <a href="#season">怎样参加联赛？</a>　${b('code','查看策略程序')}</section>`);
 }
 function downloadCard(){
    const v=find(picked.v);v.frozen=true;save();
    c.download('定稿-v'+v.id,{schema:'dicelab.card.1',version:v.id,name:title(v.card),frozen:true,card:v.card});
    freezeView();$('.pr-list').insertAdjacentHTML('afterbegin','<div class="pr-success" role="status">已定稿。请在浏览器下载记录中查看文件。</div>');
 }
 function action(btn){
    const k=btn.dataset.pr;
    if(job&&k!=='stop')return;
    if(k==='stop'){job?.abort();return;}
    if(k==='records'){show(records());return;}
    if(k==='view'){load(db.trials.find(t=>t.seq===Number(btn.dataset.index)));show(score());return;}
    if(k==='back'){if(picked){load(picked);show(score());}else show(editor());return;}
    if(k==='edit'){editing=true;show(editor());return;}
    if(k==='preset'){card={...eng().presets[btn.dataset.preset]};show(editor());return;}
    if(k==='why'){$('.pr-proof').focus({preventScroll:true});$('.pr-proof').scrollIntoView({block:'start'});return;}
    if(k==='table')return c.playRecipe(picked.card,picked.v,picked.opp);
    if(k==='run')return trial();
    if(k==='switch'){
      opp=picked.opp==='probability'?'full-29':'probability';card={...picked.card};seed=picked.seed;
      return trial();
    }
    if(k==='improve'){
      editing=true;card={...(picked.card.bid!==null?eng().presets.normal:picked.card.threshold===.5?eng().presets.steady:eng().presets.normal)};
      opp=picked.opp;seed=picked.seed;
      show(editor('还是刚才的对手和骰子，看看换个打法能不能多赢几局。'));return;
    }
    if(k==='fresh'){seed=crypto.getRandomValues(new Uint32Array(1))[0];return trial();}
    if(k==='save'){freezeView();return;}
    if(k==='freeze'){downloadCard();return;}
    if(k==='code'){c.modal('策略程序','<p>本地研究工具可读取此程序。浏览器练习只接受内置规则。</p><pre class="pr-source">'+esc(eng().python(picked.card))+'</pre>');return;}
    if(k==='raw'){c.download('练习-v'+picked.v,picked);return;}
    if(k==='probe'){
      const r=picked.rows[cursor];
      if(teacher(picked.opp)){
        const snap={id:picked.opp,policy:r.coachPlan};
        const hint=CoachLab.hint(snap,r.hands[r.seat],r.actions.slice(0,r.seat));
        c.modal(name(picked.opp)+'的示范','<div class="rules"><h3>第一步，'+eng().text(hint.action)+'</h3><p>'+hint.reason+'</p><p>只给教练看你当时的五颗骰子和之前的叫法。沿用这局开始时的打法。</p></div>');
        return;
      }
      c.inspectHand({model:picked.opp.startsWith('full')?picked.opp:'full-17',hand:r.hands[r.seat],history:r.actions.slice(0,r.seat)});
      return;
    }
    const t=picked;
    if(k==='next')cursor++;if(k==='prev')cursor--;
    if(k==='win'||k==='loss')cursor=t.rows.findIndex(r=>r.won===(k==='win'));
    cursor=Math.min(t.games-1,Math.max(0,cursor));
    $('.pr-proof').innerHTML=evidence(t);
    $('.pr-proof [data-pr="'+k+'"]')?.focus({preventScroll:true});
 }
 function render(ctx){
    if(location.hash!=='#arena'){window.Competition.render(ctx);return;}
    init();c=ctx;
    c.app.innerHTML='<div class="practice"></div>';root=c.app.firstChild;
    show(picked&&!editing?score():editor());
    root.onclick=e=>{const a=e.target.closest('[data-pr]');if(a&&!a.disabled)action(a);};
    root.onchange=e=>{if(e.target.id==='pr-opp'){opp=e.target.value;show(editor(),false);$('#pr-opp').focus({preventScroll:true});}};
    root.onsubmit=e=>{
      e.preventDefault();
      const input=e.target.elements.idea;
      const result=eng().parse(input.value,card);
      if(!result.ok){fail(result.error);input.focus({preventScroll:true});return;}
      card=result.card;editing=true;
      show(editor('已按你的想法生成打法。先看一眼，确认后再试赛。'));
      if(/教我|没玩过|新手/.test(input.value))location.hash='coach';
    };
 }
 window.addEventListener('hashchange',()=>{if(location.hash!=='#arena'){job?.abort();job=null;}});
 function guide(host,{hand,history,recipe,prepare,modal,reset}){
    const a=eng().choose(recipe.card,hand,history), label=eng().text(a), fill=a?'填入叫法':'选中开骰';
    const badge='我的第 '+recipe.id+' 版';
    host.classList.add('nm-host');
    host.dataset.nmState='rule';host.dataset.nmAction=String(a);
    host.innerHTML=`<div class="nm-card">
      <div class="nm-hd">${c.icon('bot',15)}<span>${badge}</span><button data-restore aria-label="恢复 AI 建议">${c.icon('close',14)}</button></div>
      <button class="nm-main" data-info aria-label="${badge}建议${label}，查看打法"><strong>${label}</strong><span>我的打法</span>${c.icon('arrow',14)}</button>
      <div class="nm-options"><button data-apply>${fill}</button><button data-info>看打法 ${caret()}</button></div></div>`;
    host.onclick=e=>{
      const btn=e.target.closest('button');
      if(!btn)return;
      if(btn.hasAttribute('data-restore'))return reset();
      if(btn.hasAttribute('data-apply'))return prepare(a);
      modal(badge+' · '+title(recipe.card),`<div class="rules"><h3>这一步，${label}</h3>
       <p>${explain(recipe.card)}</p><p>这一局按你的打法提示，你仍可自由出招。下一局恢复默认建议。</p>
       <div class="pr-actions"><button class="pr-minor" data-restore>恢复 AI 建议</button><button class="pr-main" data-apply>${fill}</button></div></div>`);
      const dialog=document.getElementById('modal');
      dialog.querySelector('[data-apply]').onclick=()=>{dialog.close();prepare(a);};
      dialog.querySelector('[data-restore]').onclick=()=>{dialog.close();reset();};
    };
 }
 function previewOpponent(id){
    if(!Object.hasOwn(choices,id))return;
    init();opp=id;editing=true;location.hash='arena';
 }
 window.Practice={render,link,guide,previewOpponent};
})();
