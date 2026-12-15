/*
 * Offline replay only. A public sequence is a sufficient cache key for a
 * frozen policy, because seat 0 always opens and action IDs increase.
 * Infer only the bidder's hidden hand, never the challenger's actions.
 */
(() => {
  'use strict';
  const table=[], memo=new Map(), fac=[1,1,2,6,24,120];
  function hands(prefix=[],min=1){
    if(prefix.length===5){
      const counts=Array(7).fill(0);
      for(const f of prefix)counts[f]++;
      const multiplicity=120/counts.reduce((v,k)=>v*fac[k],1);
      table.push({hand:prefix,counts,weight:multiplicity/7776});
    }else for(let f=min;f<=6;f++)hands([...prefix,f],f);
  }
  hands();
  const weights=Float64Array.from(table,row=>row.weight);
  function posterior(modelId,h){
    if(!h.length)return weights;
    const k=modelId+'/'+h.join('.');
    if(memo.has(k))return memo.get(k);
    const prev=h.slice(0,-1),seat=prev.length%2,action=h[prev.length];
    const prior=h.length>2?posterior(modelId,h.slice(0,-2)):weights;
    if(!prior)return null;
    const probs=new Float64Array(table.length);
    let total=0;
    for(let i=0;i<table.length;i++){
      if(!prior[i])continue;
      const p=window.Dice.infer(modelId,table[i].hand,prev,seat).probs[action];
      probs[i]=prior[i]*p;
      total+=probs[i];
    }
    if(!(total>0))return null;
    for(let i=0;i<probs.length;i++)probs[i]/=total;
    if(memo.size>=512)memo.delete(memo.keys().next().value);
    memo.set(k,probs);
    return probs;
  }
  function audit(modelId,hand,history,known=true){
    if(!history.length)return null;
    const a=history[history.length-1],f=(a-1)%6+1,wild=window.Dice.isWild(history)&&f!==1;
    const need=Math.ceil(a/6)-hand.filter(v=>v===f||wild&&v===1).length;
    const post=known?posterior(modelId,history):null;
    let p0=0,p1=0;
    for(let i=0;i<table.length;i++){
      const c=table[i].counts;
      if(c[f]+(wild?c[1]:0)<need){
        p0+=weights[i];
        if(post)p1+=post[i];
      }
    }
    return {prior:Math.min(1,p0),posterior:post?Math.min(1,p1):null};
  }
  // Exact marginal over the 7,776 ordered throws, including repeated faces.
  const habits=new Map();
  function openingHabit(id){
    if(habits.has(id))return habits.get(id);
    const legal=window.Dice.legal([]), mass=new Float64Array(61);
    const rows=table.map(({hand,weight})=>{
      const {probs}=window.Dice.infer(id,hand,[],0);
      for(const a of legal)mass[a]+=weight*probs[a];
      return probs;
    });
    const a=legal.sort((u,v)=>mass[v]-mass[u])[0], f=(a-1)%6+1;
    let numerator=0,denominator=0;
    table.forEach(({counts,weight},i)=>{
      if(counts[1]||counts[f])return;
      numerator+=weight*rows[i][a];
      denominator+=weight;
    });
    const result={a,f,mean:mass[a],empty:numerator/denominator};
    habits.set(id,result);
    return result;
  }
  window.DiceBelief=Object.freeze({audit,openingHabit});
})();
(() => {
  'use strict';
  const $ = s => document.querySelector(s);
  const app = $('#app'), dialog = $('#modal'), lab = window.LAB, engine = window.Dice;
  if (!lab || !engine || !lab.models?.length) {
    app.innerHTML = '<p role="alert">未能读取本地模型。请打开完整的 DiceLab 离线版，或检查 data.js 和 engine.js 是否与页面位于同一目录。</p>';
    return;
  }
  const shapes = {
    lens:'M2 11.5S5.5 5 12 5s10 6.5 10 6.5S18.5 18 12 18 2 11.5 2 11.5ZM15 11.5a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
    book:'M3 5q4-2 9 1 5-3 9-1v15q-5-2-9 0-5-2-9 0V5zm9 1v14',
    flask:'M9 3h6M10 3v6L3.6 19.2Q3 21 5 21h14q2 0 1.4-1.8L14 9V3M7 14h10',
    grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
    jazz:'M9 17V6l11-3v12M9 9l11-3M9 17a3 2.6 0 1 1-6 0 3 2.6 0 1 1 6 0ZM20 15a3 2.6 0 1 1-6 0 3 2.6 0 1 1 6 0Z',
    shake:'M7 7h10l2 13H5L7 7zm-1 0h12m-9-3h6M3 7Q1 11 3 15M21 7q2 4 0 8M11 13l1-1 1 1-1 1z',
    expand:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',
    shrink:'M9 3v6H3m12-6v6h6M3 15h6v6m6 0v-6h6',
    scout:'M2 12S5 5 12 5s10 7 10 7-3 7-10 7S2 12 2 12Zm13 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
    users:'M14 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM3 20a7 5.5 0 0 1 14 0M17 5a3 3 0 0 1 0 6m2 4q3 .5 3 4',
    play: 'M6 8h12q3 0 3 3v7q0 3-3 3H6q-3 0-3-3v-7q0-3 3-3ZM6 4h12M8 2h8M7.5 12h.01M12 14.5h.01M16.5 17h.01',
    replay: 'M3 11a9 9 0 1 1 2.6 7.4M3 4.5v6.6h6.6M10 8.7v6.6l5-3.3Z',
    train: 'M2 12h5l3.5-9 4 18 3.4-9H22',
    tests: 'M5 21h-2V10h4v11ZM10 21V3h4v18ZM17 21V7h4v14ZM3 21h18',
    help: 'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 0 1 19 0ZM9 9.5a3 3 0 1 1 4.5 2.6c-1.3.8-1.5 1.3-1.5 2.3M12 17h.01',
    mute: 'M2 9h4l5-4v14l-5-4H2ZM16 10l5 5M21 10l-5 5',
    sound: 'M2 9h4l5-4v14l-5-4H2ZM15 8q4 4 0 8M18.5 5q6.5 7 0 14',
    rules: 'M6 20c-3 0-3-4 0-4h13V3H6q-2 0-2 2v12M7 20h12m-2-4v4m-9-12h7m-7 4h4',
    bot: 'M6 8h12q3 0 3 3v6q0 3-3 3H6q-3 0-3-3v-6q0-3 3-3ZM12 4v4M11 4a1 1 0 1 1 2 0 1 1 0 1 1-2 0M8 13v2M16 13v2M1 13v2M23 13v2',
    human: 'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 20a8 6.5 0 1 1 16 0Z',
    list: 'M4 6h1m4 0h11M4 12h1m4 0h11M4 18h1m4 0h11',
    down: 'M6.5 9.5l5.5 5.5 5.5-5.5', next: 'M9 6l6 6-6 6', prev: 'M15 6l-6 6 6 6',
    minus: 'M6 12h12', plus: 'M5 12h14M12 5v14',
    close:'M5 5l14 14M19 5 5 19',
    arrow: 'M3 12h17M14 5l7 7-7 7',
    download: 'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
    check:'M4 12l5 5L20 6', lock:'M5 11h14v10H5ZM8 11V7a4 4 0 1 1 8 0v4',
    flag: 'M5 22V3c5 3 9-3 15 0v11c-6-3-10 3-15 0',
  };
  function icon(name,size=20){
    return '<svg class="icon" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="'+shapes[name]+'"/></svg>';
  }
  const esc = s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
  const word = lab.historyLabels;
  const pct = (x,n=1)=>Number.isFinite(x)?(x*100).toFixed(n)+'%':'—';
  const fmt = n=>Number.isFinite(n)?n.toLocaleString('zh-CN'):'—';
  const short = n=>n>=10000? +(n/10000).toFixed(1)+' 万':fmt(n);
  const byId = id=>lab.models.find(m=>m.id===id);
  const modelName = id=>esc((byId(id)||lab.runs.find(m=>m.id===id))?.label||id);
  const primary = [['play','对战桌'],['arena','我的打法','bot'],['replay','逐步回放'],['tests','实验室']];
  const laboratory = [['tests','实验结果'],['lens','策略观察台'],['train','训练曲线'],['research','自主研究','flask']];
  const titles = Object.fromEntries([...primary,...laboratory,
    ['benchmark','大师体检'],['coaches','教练训练成绩'],['coach','AI 教我玩一局'],['connect','让 AI 参赛'],['rounds','全员循环赛'],['season','赛季榜']]);
  const mainNav=$('header nav'), labNav=$('#lab-nav');
  const menu=links=>links.map(([id,t,symbol])=>'<a href="#'+id+'">'+icon(symbol||id,18)+'<span>'+t+'</span></a>').join('');
  mainNav.innerHTML=menu(primary);
  labNav.innerHTML=menu(laboratory);
  const route=()=>{
    const key=location.hash.slice(1);
    if(key.startsWith('connect/'))return 'connect';
    return Object.hasOwn(titles,key)?key:'play';
  };
  function navigation(page){
    const sub=['coaches','rounds','benchmark'].includes(page)?'tests':page;
    const inLab=laboratory.some(([id])=>id===sub);
    const section=inLab?'tests':page==='coach'?'play':['season','connect'].includes(page)?'arena':page;
    labNav.hidden=!inLab;
    for(const [bar,active] of [[mainNav,section],[labNav,inLab?sub:null]]){
      for(const a of bar.children){
        if(a.hash.slice(1)===active)a.setAttribute('aria-current','page');
        else a.removeAttribute('aria-current');
      }
    }
    document.title=titles[page]+' · DiceLab';
    return section;
  }
  $('.lab-guide').insertAdjacentHTML('afterbegin',icon('book',17));
  $('.help').insertAdjacentHTML('afterbegin',icon('help',18));

  // Each hand uses independent rejection sampling, including on file://.
  const randBuf = new Uint32Array(1);
  const random = ()=>crypto.getRandomValues(randBuf)[0]/4294967296;
  function roll() {
    let x; do { x = crypto.getRandomValues(randBuf)[0]; } while(x>=4294967292);
    return 1 + x % 6;
  }
  const storeKey='diceLab.singleHand.v1';
  const table=window.DiceTable, slot=(g,p)=>(p-g.seat+g.n)%g.n;
  const threshold=k=>[null,.23,.50,.69,.38,.59][k];
  const scores=Array.from({length:7},(_,n)=>({rounds:0,points:Array(n).fill(0)}));
  const optionsFor=g=>table.legal(g.n,g.history);
  let archives=[],players=2;
  try{
    const n=Number(localStorage.getItem('diceLab.tableSize'));
    if(Number.isInteger(n)&&n>=2&&n<=6)players=n;
    const saved=JSON.parse(localStorage.getItem(storeKey)||'[]');
    for(const g of Array.isArray(saved)?saved:[]){
      try{
        if(!g?.done||!Array.isArray(g.hands)||!Number.isInteger(g.seat))continue;
        g.n=g.hands.length;
        if(g.seat<0||g.seat>=g.n)continue;
        if(g.coach){
          if(g.n!==2||g.demo||g.coach.id!==g.model||!CoachTable.find(g.model))continue;
        }else if(g.n===2?!byId(g.model):g.demo||g.model!=='probability-v1')continue;
        const result=table.settle(g.hands,g.history);
        if(g.winner!==result.winner)continue;
        archives.push(Object.assign(g,result));
        if(archives.length>=50)break;
      }catch{}
    }
  }catch{}
  let sound=true;
  try{sound=localStorage.getItem('diceLab.cupSound')!=='off';}catch{}
  const cupAudio=(key)=>{if(sound&&!document.hidden&&tab()==='play')window.CupSound?.[key]();};
  const reduced=()=>window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function cue(kind){
    if(sound&&!document.hidden&&tab()==='play')window.CupSound?.cue(kind);
  }
  const expand=$('[data-cmd=expand]');
  function displayMode(){
    const on=!!(document.fullscreenElement||document.webkitFullscreenElement);
    expand.innerHTML=icon(on?'shrink':'expand',18);
    expand.title=on?'退出全屏':'进入全屏';
    expand.setAttribute('aria-label',expand.title);
    expand.setAttribute('aria-pressed',String(on));
    expand.hidden=!(document.fullscreenEnabled||document.webkitFullscreenEnabled);
  }
  async function toggleScreen(){
    const el=document.documentElement;
    try{
      if(document.fullscreenElement||document.webkitFullscreenElement)
        await (document.exitFullscreen||document.webkitExitFullscreen).call(document);
      else await (el.requestFullscreen||el.webkitRequestFullscreen).call(el);
    }catch{announce('当前浏览器无法进入全屏');}
    displayMode();
  }
  for(const change of ['fullscreenchange','webkitfullscreenchange'])document.addEventListener(change,displayMode);
  displayMode();
  function soundIcon(){
    const b=$('[data-cmd=sound]');
    b.innerHTML=icon(sound?'sound':'mute');
    b.title=sound?'静音':'开启声音';
    b.setAttribute('aria-label',b.title);b.setAttribute('aria-pressed',String(sound));
  }
  // Music starts only after a user explicitly opts in, for this page session.
  let music=false, playing=false;
  function syncMusic(){
    const button=$('[data-cmd=jazz]');
    button.hidden=tab()!=='play'||!window.RoomJazz;
    let active=music&&sound&&!button.hidden&&!document.hidden;
    if(active!==playing){
      if(!active)window.RoomJazz?.stop();
      else if(!window.RoomJazz.start()){active=music=false;announce('浏览器暂时无法播放音乐。');}
      playing=active;
    }
    button.innerHTML=icon('jazz',19);
    button.title=active?'关闭爵士乐':'开启爵士乐';
    button.setAttribute('aria-label',button.title);
    button.setAttribute('aria-pressed',String(active));
  }
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden)window.CupSound?.stop();
    else if(tab()==='play'&&phase!=='ready')cupAudio('unlock');
    syncMusic();
  });
  window.addEventListener('pagehide',()=>{window.CupSound?.stop();window.RoomJazz?.stop();playing=false;});
  window.addEventListener('pageshow',()=>syncMusic());
  const count = a=>Math.ceil(a/6);
  const face = a=>(a-1)%6+1;
  const bid = (n,f)=>(n-1)*6+f;
  const label = a=>a===0?'开骰':count(a)+' 个 '+face(a);
  // The renderer and the highlighted section are independent on subpages.
  const renderers = {benchmark:'tests',rounds:'tests',coaches:'tests',coach:'play',research:'tests',arena:'tests',connect:'tests',season:'tests'};
  const tab = (page=route())=>renderers[page]||page;
  const last = xs=>xs[xs.length-1];
  const handLabel=(g,p)=>g.demo?(p?'模型 B':'模型 A'):room.title(g,p);
  const who = (g,i)=>handLabel(g,i%g.n);
  const savedOpponent=DiceLevels.saved();
  let selected=byId(savedOpponent)?.id||lab.defaultId||lab.models[0].id, game;
  let selectedCoach=CoachTable.find(savedOpponent)?.id||null;
  const sessions=new Map();
  function scoreboard(g){
    if(!sessions.has(g.model))sessions.set(g.model,{win:0,loss:0});
    return sessions.get(g.model);
  }
  let quantity=3, point=1, busy=false, rp=archives[0], step=0, view='moving';
  let run=lab.runs.find(x=>x.id===lab.defaultId)||lab.runs[0],metric='win_rate';
  let testId=lab.matches.find(m=>m.model===lab.defaultId)?.model||lab.matches[0]?.model;
  let phase='ready', held=null, originX=0,originY=0, exampleFirst=17, drag=0;
  const cast=n=>Array.from({length:n},()=>Array.from({length:5},roll));
  function makeGame(demo=false){
    const n=demo?2:players;
    // Keep the human at the bottom while rotating the opener clockwise.
    const seat=demo?0:n===2?+(random()>=.5):(n-scores[n].rounds%n)%n;
    const coached=!demo&&n===2&&selectedCoach;
    return {n,seat,model:coached|| (n===2?selected:'probability-v1'),
      ...(coached?{coach:CoachLab.start(selectedCoach),coachTrace:[]}:{}),
      hands:demo?cast(n):Array.from({length:n},()=>[]),
      history:[],demo,done:false,created:Date.now()};
  }
  function sample(g){
    const i=g.history.length%g.n;
    if(g.n>2)return table.choose(g.n,g.hands[i],g.history,threshold(slot(g,i)));
    if(g.coach){
      // The opponent sees only its five dice and public calls. Keep the actual
      // pre-action probability for replays even after its memory changes.
      const own=g.hands[i].slice(), h=g.history.slice();
      const a=CoachLab.choose(g.coach,own,h,random());
      g.coachTrace[h.length]={prob:CoachLab.probs(g.coach,own,h)[a]};
      return a;
    }
    const {probs}=engine.infer(g.model,g.hands[i],g.history,i);
    const actions=engine.legal(g.history);
    let t=random()*actions.reduce((s,a)=>s+probs[a],0);
    for(const a of actions){t-=probs[a];if(t<0)return a;}
    return last(actions);
  }
  function move(g,a){
    if(g.done||!optionsFor(g).includes(a))throw new Error('无效行动');
    if(a){g.history.push(a);return;}
    g.done=true;
    Object.assign(g,table.settle(g.hands,g.history));
    if(!g.demo){
      if(g.coach)CoachLab.learn(g.coach,1-g.seat,g.history.slice(),g.winner!==g.seat);
      const ledger=scores[g.n];
      ledger.rounds++;
      g.rewards.forEach((v,p)=>ledger.points[slot(g,p)]+=v);
    }
    archives=[g,...archives.filter(x=>x!==g)].slice(0,50);
    try{localStorage.setItem(storeKey,JSON.stringify(archives));}catch{}
    if(!g.demo&&g.n===2)scoreboard(g)[g.winner===g.seat?'win':'loss']++;
    if(tab()!=='replay'||g.demo||!rp){rp=g;step=g.history.length;}
  }
  function pickFace(){
    const valid=optionsFor(game).filter(a=>a&&count(a)===quantity);
    if(!valid.length){point=0;return;}
    if(valid.includes(bid(quantity,point)))return;
    point=face(valid.find(a=>face(a)>1)||valid[0]);
  }
  function pickBid(){
    const candidate=optionsFor(game).find(a=>a>0);
    quantity=candidate?count(candidate):5*game.n;
    point=0;pickFace();
    // Only prefill in guided practice, once when a new turn starts. A manual
    // edit survives repainting. No instruction is sent until the player clicks.
    if(game.coach?.guided&&!game.recipe){
      const i=game.history.length;
      const hint=game.coachTrace[i]??=CoachLab.hint(game.coach,game.hands[game.seat].slice(),game.history.slice());
      if(hint.action){quantity=count(hint.action);point=face(hint.action);}
    }
  }
  function announce(s){$('#announce').textContent=s;}
  function drawLive(){
    if(tab()==='play'&&location.hash!=='#coach')play();
  }
  function openCup(){
    if(phase!=='bids')return;
    phase='opening';busy=true;
    const current=game;
    drawLive();
    if(reduced())cupAudio('reveal');
    else {
      cue('open');
      setTimeout(()=>{if(game===current&&phase==='opening')cupAudio('reveal');},150);
    }
    setTimeout(()=>{
      if(game!==current||phase!=='opening')return;
      move(game,0);phase='result';advance();
      const delta=game.rewards[game.seat];
      if(delta)cue(delta===1?'win':'loss');
    },reduced()?45:game.n>2?1400:1250);
  }
  function advance(){
    busy=!game.done && game.history.length%game.n!==game.seat;
    if(!busy && !game.done)pickBid();
    drawLive();
    if(busy){
      const current=game;
      setTimeout(()=>{
        if(current!==game||game.done||phase!=='bids')return;
        const action=sample(game);
        if(!action){openCup();return;}
        move(game,action);
        cue('answer');
        advance();
      },reduced()?220:game.n===2?760:1020);
    }else if(game.done)announce(resultTitle(game)+'。'+resultText(game));
    else announce(game.history.length?who(game,game.history.length-1)+' 叫了 '+label(last(game.history))+'。轮到你。':'你先叫，至少 '+(game.n+1)+' 个。');
  }
  function newGame(shakeNow=false,e=null){
    game=makeGame();phase='ready';busy=false;held=null;
    if(shakeNow)shake(e);else drawLive();
  }
  function shake(e){
    if(phase!=='ready')return;
    if(e){held=e.pointerId;originX=e.clientX;originY=e.clientY;}
    drag=0;
    cupAudio('unlock');
    phase='shaking';busy=true;
    const current=game;
    drawLive();announce('正在摇骰');
    let cycles=0;
    function burst(){
      if(game!==current||phase!=='shaking')return;
      cycles++;
      cupAudio('shake');
      setTimeout(()=>{
        if(game!==current||phase!=='shaking')return;
        if(held!==null&&cycles<4&&tab()==='play'&&!reduced()){burst();return;}
        held=null;
        // Generate all faces once. The motion and timing never influence them.
        game.hands=cast(game.n);phase='lifting';
        drawLive();cupAudio('lift');
        setTimeout(()=>{
          if(game!==current||phase!=='lifting')return;
          phase='bids';advance();
        },reduced()?50:900);
      },reduced()?110:820);
    }
    burst();
  }
  function release(e){
    if(held!==e.pointerId)return;
    held=null;
    $('.felt')?.style.setProperty('--drag','0px');
    $('.felt')?.style.setProperty('--lean','0deg');
    $('.felt')?.style.setProperty('--up','0px');
  }
  document.addEventListener('pointerdown',e=>{
    if(e.button!==0||!e.isPrimary)return;

    if(phase==='result'&&e.target.closest('[data-cmd="new"]')){e.preventDefault();newGame(true,e);return;}
    if(!e.target.closest('[data-cmd="shake"]'))return;
    if(phase==='ready'){e.preventDefault();shake(e);}
  });
  document.addEventListener('pointermove',e=>{
    if(phase!=='shaking'||held!==e.pointerId||reduced())return;
    const board=$('.felt:not(.replaying)');
    if(!board)return;
    const limit=Math.min(94,board.clientWidth*.15);
    drag=Math.max(-limit,Math.min(limit,(e.clientX-originX)*.8));
    board.style.setProperty('--drag',drag+'px');
    board.style.setProperty('--lean',drag/limit*12+'deg');
    const up=Math.min(0,Math.max(-board.clientHeight*.075,(e.clientY-originY)*.66));
    board.style.setProperty('--up',up+'px');
  });
  window.addEventListener('pointerup',release);
  window.addEventListener('pointercancel',release);
  window.addEventListener('blur',()=>{held=null;});
  function demo(){
    const g=makeGame(true);
    while(!g.done)move(g,sample(g));
    step=0; view='moving'; replay();
  }
  function resultTitle(g){
    if(g.n>2)return handLabel(g,g.winner)+' 获胜';
    return g.demo?handLabel(g,g.winner)+' 获胜':handLabel(g,g.winner)+'赢了';
  }
  function resultText(g){
    const a=last(g.history), total=g.count;
    if(g.n>2)return handLabel(g,g.caller)+' 开 '+handLabel(g,g.bidder)+'，实际有 '+total+' 个 '+face(a)+'，'+(total>=count(a)?'叫骰成立':'叫骰不成立');
    return who(g,g.history.length)+(who(g,g.history.length)==='AI'?' ':'')+'开骰，实际有 '+total+' 个 '+face(a)+'，'+(total>=count(a)?'叫骰成立':'叫骰不成立');
  }
  // Pips are inset into a softly beveled face. Concealed dice intentionally share one back.
  const pips=[[],[5],[3,7],[3,5,7],[1,3,7,9],[1,3,5,7,9],[1,3,4,6,7,9]];
  function die(n,cls=''){
    return '<span class="die d'+n+' '+cls+'" aria-hidden="true">'+(n?pips[n].map(x=>'<i style="grid-area:'+Math.ceil(x/3)+' / '+((x-1)%3+1)+'"></i>').join(''):
    '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor"><path d="M16 2 30 16 16 30 2 16Z"/><path d="M16 7q.5 8 9 9-8 .5-9 9-.5-8-9-9 8-.5 9-9Z" fill="currentColor"/><path d="M2 5h3V2m22 0v3h3v0M2 27h3v3m22 0v-3h3"/></svg>')+'</span>';
  }
  const bidIcon=a=>a?'<span class="bid-icon" aria-label="'+label(a)+'">'+count(a)+' <span class="times">×</span> '+die(face(a))+'</span>':'<b class="called">开骰</b>';
  function diceRow(g,p,hidden,done){
    const a=last(g.history),f=face(a),wild=engine.isWild(g.history);
    return '<div class="dice-row '+(p===g.seat?'mine':'rival')+'" aria-label="'+handLabel(g,p)+(hidden?'的骰子已隐藏':'的骰子 '+g.hands[p].join('、'))+'">'+
      g.hands[p].map(v=>die(hidden?0:v,'piece '+(done?(v===f||v===1&&wild?'hit':'dim'):'') )).join('')+'</div>';
  }
  const arc='<svg class="arcs" viewBox="0 0 800 220" preserveAspectRatio="none" aria-hidden="true"><g fill="none" stroke="currentColor"><path d="M-30 207Q400 -134 830 207 M-30 217Q400 -124 830 217"/><path d="M-30 190Q400 -151 830 190" stroke-width="5" stroke-dasharray="1 12"/></g></svg>';
  const multi=window.createTableView({icon,die,label,bidIcon,diceRow,handLabel,threshold,arc});
  const room=window.createDiceRoom({icon,die,diceRow,bidIcon,slot,amount:multi.amount,face,count});
  function historyStrip(g){
    const all=g.done?[...g.history,0]:g.history;
    return '<div class="log"><div class="log-label">'+icon('list',18)+'叫骰记录'+(all.length?'<small>'+all.length+'</small>':'')+'</div>'+
    (all.length?'<ol class="moves">'+all.map((a,i)=>'<li class="'+(i%g.n===g.seat?'self':'')+'">'+room.faceOf(g,i%g.n)+'<span>'+room.title(g,i%g.n)+'</span>'+bidIcon(a)+'</li>').join('')+'</ol>':
    '<p class="empty">还没有人叫骰</p>')+'</div>';
  }
  // These visible examples are from previously completed self-play, never the live AI's hand.
  let exampleId=lab.defaultId;
  function explain(id){
    const model=byId(id);
    const hand=[1,2,3,4,4],h=[exampleFirst,23,24];
    const {probs}=engine.infer(id,hand,h,1);
    const top=engine.legal(h).sort((a,b)=>probs[b]-probs[a]).slice(0,3);
    const remembered=h.slice(({full:0,two:-2,last:-1})[model.history]);
    const desc='这一步，赤狐记得'+remembered.map(label).join(' → ')+'。';
    return '<div class="policy-example">'+
      '<div class="v-row"><h2>AI 怎么选？</h2><button class="hint-link" data-cmd="policy-help">'+icon('help',16)+'策略说明</button></div>'+
      '<div class="hand-example"><span>AI 示例手牌</span><div aria-label="1、2、3、4、4">'+hand.map(v=>die(v)).join('')+'</div></div>'+
      '<div class="scenario"><div><b>对方先叫</b><span>换个首叫试试</span></div>'+
      '<div class="scenario-switch">'+[17,18].map(a=>'<button data-cmd="example" data-arg="'+a+'" aria-pressed="'+(a===exampleFirst)+'">'+label(a)+'</button>').join('')+'</div>'+
      '<p>赤狐叫 4 个 5，对方又叫 4 个 6。</p></div><p class="model-brief">'+desc+'</p>'+
      '<div class="v-row odds-heading"><b>AI 接下来会怎么选</b><span>选择概率</span></div>'+
      '<div class="bars">'+top.map((a,i)=>'<div '+(i===0?'class="active"':'')+'><span>'+label(a)+'</span><i><b style="width:'+pct(probs[a],4)+'"></b></i><strong>'+(probs[a]<.00005?'&lt;0.01%':pct(probs[a],2))+'</strong></div>').join('')+'</div>'+
      '<p class="small policy-note">仅列前三项。选择概率和开骰胜率是两回事。</p></div>';
  }
  function policyHelp(){
    const id=exampleId,model=byId(id);
    const {a,f,mean,empty}=window.DiceBelief.openingHabit(id);
    const absent=f===1?'没有 1 点':'既没有 '+f+' 点，也没有万能 1 点';
    const show=p=>p<.00005?'低于 0.01%':p>.99995?'超过 99.99%':'为 '+pct(p,2);
    modal('这个 AI 是怎么训练的？','<div class="rules"><h3>'+esc(model.label)+' · 已训练 '+fmt(model.episodes)+' 局</h3>'+
      '<p>用 PPO 强化学习跟自己、旧版本和固定打法的对手反复对战，赢一局得 1 分，输一局扣 1 分。这个页面内置了训练好的模型，实战时参数固定。</p>'+
      '<h3>策略决定每一手怎么选</h3><p>它只看自己的五颗骰子、先后手、万能状态和'+word[model.history]+'，按概率在合法动作中选一招。开骰占 90%，意思是同样的局面平均十次开九次。开了能否赢是另一个问题。</p>'+
      '<h3>它先手时最爱叫什么？</h3><p>拿到随机手牌，它最常叫「<b>'+label(a)+'</b>」，概率'+show(mean)+'。当它手上'+absent+'时，这样叫的概率'+show(empty)+'。统计按出现概率加权了全部 252 种手牌。</p>'+
      '<h3>为什么有 17、29、43？</h3><p>这是区分各次训练的随机种子，数字大小与强弱无关。标有「第几步」的是训练时的旧版本。</p>'+
      '<h3>怎么读这个例子？</h3><p>对手先叫 3 个 5 或 3 个 6，接着 AI 叫 4 个 5，对手叫 4 个 6。只看最近 2 次叫骰的模型能看到后两次，只看最近 1 次的模型只看到 4 个 6。只有看本局全部叫骰的模型能区分这两个首叫。</p></div>');
  }
  function actions(){
    if(game.done){
      return '<div class="end"><div class="end-dice">'+bidIcon(last(game.history))+'</div><p>'+(game.n>2?resultText(game):who(game,game.history.length-1)+' 的最后一次叫骰')+'</p><div class="row">'+
        '<button class="btn ghost" data-cmd="review">'+icon('replay',17)+'复盘</button><button class="btn primary" data-cmd="new">再摇一局'+icon('arrow',18)+'</button></div></div>';
    }
    const legal=optionsFor(game),allowed=legal.filter(a=>a>0);
    const go=allowed.length>0&&!busy;
    const canOpen=legal.includes(0)&&!busy;
    const min=allowed.length?count(allowed[0]):5*game.n;
    const off=yes=>yes?'disabled':'';
    const current=last(game.history);
    return '<div class="control"><div class="q-row"><label id="q-title">数量</label><div class="stepper" role="group" aria-labelledby="q-title">'+
    '<button data-cmd="sub" '+off(!go||quantity<=min)+' aria-label="减少数量">'+icon('minus',22)+'</button><strong>'+quantity+'</strong>'+
    '<button data-cmd="add" '+off(!go||quantity>=5*game.n)+' aria-label="增加数量">'+icon('plus',22)+'</button></div></div>'+
    '<div class="face-label"><span>点数</span><small>'+(busy?'等待 AI 行动':!go?'已到最高叫法，只能开骰':point===1&&engine.isWild(game.history)?'叫 1 后，本局取消万能':current?'增加数量或同量提高点数':'至少 '+(game.n+1)+' 个')+'</small></div>'+
    '<div class="choices" role="group" aria-label="选择点数">'+[1,2,3,4,5,6].map(f=>'<button aria-label="'+f+' 点" data-cmd="face" data-arg="'+f+'" aria-pressed="'+(go&&point===f)+'" '+off(!go||!legal.includes(bid(quantity,f)))+'>'+die(f)+'</button>').join('')+'</div>'+
    '<div class="row"><button class="btn ghost" data-cmd="challenge" '+off(!canOpen)+'>开骰</button>'+
    '<button class="btn primary" data-cmd="raise" '+off(!go)+'>'+(go?'叫 '+quantity+' 个 '+point+icon('arrow',18):busy?'等待中…':'无法加叫')+'</button></div></div>';
  }
  function play(){
    const ledger=scores[game.n];
    app.innerHTML='<div class="live-grid room-view">'+
      room.felt(game,phase,ledger.rounds+Number(!game.done),busy)+
      room.dock(game,phase,ledger.points,scoreboard(game),multi.selector,actions)+'</div>';
    window.DiceCups.animate?.(phase);
    if(phase==='bids'&&!busy){
      previewFace(false);
      const host=document.createElement('div');
      host.className='nm-turn';
      $('.deck').prepend(host);
      const current=game,turn=game.history.length;
      const coaching=game.coach&&!game.recipe;
      const hint=coaching?(game.coachTrace[turn]??=CoachLab.hint(game.coach,game.hands[game.seat].slice(),game.history.slice())):null;
      if(game.coach?.guided&&hint&&(!hint.action||hint.action===bid(quantity,point))){
        $('#actions [data-cmd="'+(hint.action?'raise':'challenge')+'"]').classList.add('nm-confirm');
      }
      const advice=game.recipe?Practice.guide:coaching?CoachTable.guide:NextMove.mount;
      advice(host,{context:'play',players:game.n,model:game.model,recipe:game.recipe,modal,icon,coach:game.coach,hint,
        reset:()=>{if(current===game&&host.isConnected){delete game.recipe;play();}},
        hand:game.hands[game.seat],history:game.history,
        prepare:a=>{
          // Never send the bid here. An explicit action in the dock is required.
          if(!host.isConnected||game!==current||tab()!=='play'||phase!=='bids'||busy||
             game.history.length!==turn||!optionsFor(game).includes(a))return;
          if(a){
            quantity=count(a);point=face(a);
            $('#actions').innerHTML=actions();
            previewFace(true);
          }
          const target=$('#actions [data-cmd="'+(a?'raise':'challenge')+'"]');
          document.querySelectorAll('.nm-confirm').forEach(b=>b.classList.remove('nm-confirm'));
          target.classList.add('nm-confirm');
          target.focus({preventScroll:true});
          cue('select');
          announce(a?'已填入'+NextMove.text(a)+'，请确认。':'已选中开骰，请确认。');
        }
      });
    }
    if(dialog.open&&dialog.querySelector('.log'))showHistory();
  }
  function showHistory(){
    modal('叫骰记录',historyStrip(game));
    const list=dialog.querySelector('.moves');
    if(list)list.scrollTop=list.scrollHeight;
  }
  function scout(){
    if(game.n===2)return models();
    modal('本桌玩家','<a class="go-practice" href="#arena">帮我想个打法，先试 100 局 '+icon('arrow',16)+'</a>'+multi.lobby(game,scores[game.n].points));
  }
  function options(entries,value){
    return entries.map(([id,name])=>'<option value="'+esc(id)+'" '+(String(value)===String(id)?'selected':'')+'>'+esc(name)+'</option>').join('');
  }
  const select=(id,descr,entries,value)=>'<label class="select"><select id="'+id+'" aria-label="'+descr+'">'+options(entries,value)+'</select>'+icon('down',16)+'</label>';
  const heading=(title,desc,content)=>'<div class="heading"><div><h1>'+title+'</h1><p>'+desc+'</p></div><div class="tools">'+content+'</div></div>';
  function callOdds(g,pos){
    if(!pos)return '';
    const p=pos%2, known=g.demo||p===g.seat;
    const odds=window.DiceBelief.audit(g.model,g.hands[p],g.history.slice(0,pos),known);
    return '<div class="call-odds"><button data-cmd="odds-help">此时开骰的胜率 '+icon('help',15)+'</button>'+
      '<div><span>仅按骰面 <b>'+pct(odds.prior)+'</b></span><span>'+
      (known?'结合叫骰 <b>'+pct(odds.posterior)+'</b>':'真人对手，未推断策略')+'</span></div></div>';
  }
  const oddsHelp=()=>modal('如何估算开骰胜率？','<div class="rules"><h3>仅按骰面</h3><p>站在当前行动方的视角，假设对方掷出五颗公平骰子。按真实出现概率加权全部 252 种手牌，计算上一次叫骰不成立的概率。</p><h3>结合叫骰</h3><p>如果上一次是模型叫骰，我们还知道其策略。用模型对每种可能手牌逐步重算它选择每次叫法的概率，再按贝叶斯公式更新各手牌的权重，重新计算开骰胜率。</p><p>真人的策略未知，不能这样推断。即使切换到双方手牌视角，推断也不会读取对方的真实骰子。</p><p class="small">这里单算直接开骰的胜率。上方的逐招对比还会估算继续叫骰的结果，使用的对手假设见对比表。</p></div>');
  let probe=null;
  function inspectHand(initial){
    probe=initial;location.hash='lens';
  }
  const specimens=window.Archive?.examples.map(row=>({
    n:2,seat:0,demo:true,done:true,model:'full-17',hands:row.hands,history:row.bids,
    example:row.game,created:'example-'+row.game,...table.settle(row.hands,row.bids)
  }))||[];
  const allGames=()=>[...archives,...specimens];
  function replay(){
    if(!rp&&specimens.length){rp=specimens[0];step=3;}
    if(!rp){app.innerHTML='<button class="btn primary" data-cmd="demo">双人模拟</button>';return;}
    const g=rp;
    step=Math.max(0,Math.min(g.history.length+1,step));
    window.ReviewView.render({app,g,step,view,games:allGames(),icon,die,diceRow,bidIcon,slot,room,modelName,handLabel,threshold,who,label,
      resultText,resultTitle,odds:callOdds,inspectHand,lab,download,
      go:i=>{step=i;replay();},selectGame:(row,i)=>{rp=row;step=i;view='moving';replay();}});
  }
  function train(){
    window.TrainingView.render({app,lab,run,metric,download,icon,
      changeRun:id=>{const row=lab.runs.find(r=>r.id===id);if(row){run=row;train();}},
      changeMetric:key=>{metric=key;train();}
    });
  }
  function lens(){
    const initial=probe;probe=null;
    window.LensView.render({app,lab,initial,icon});
  }
  function faceModel(id){
    if(!byId(id))return;
    if(!game.done&&phase!=='ready'){
      modal('还有一局没结束','<div class="rules"><p>你可以先回桌继续这局，结束后再来挑战「'+modelName(id)+'」。</p><a href="#play" class="ra-button">回到对战桌</a></div>');
      return;
    }
    selected=id;selectedCoach=null;players=2;
    try{localStorage.setItem('diceLab.tableSize','2');}catch{}
    newGame();location.hash='play';
  }
  function chooseCoach(){
    if(players!==2||(!game.done&&phase!=='ready'))return;
    CoachTable.pick({active:selectedCoach,modal,room,icon,reset:id=>{
      if(!game.done&&phase!=='ready')return;
      CoachLab.reset(id);
      challengeCoach(id);
    }});
  }
  function challengeCoach(id){
    if(!CoachTable.find(id))return;
    if(!game.done&&phase!=='ready'){
      modal('还有一局没结束','<div class="rules"><p>先回桌打完这局，再来挑战教练。</p><a href="#play" class="ra-button">继续这一局</a></div>');
      return;
    }
    dialog.close();
    players=2;selectedCoach=id;
    try{localStorage.setItem('diceLab.tableSize','2');}catch{}
    newGame();location.hash='play';
    cue('seat');announce('已选 '+CoachTable.name(id)+'，摇骰开始对练。');
  }
  function playRecipe(card,id,opponent){
    if(!game.done&&phase!=='ready'){
      modal('还有一局没结束','<div class="rules"><p>打完这局，再从「我的打法」带上新招。</p><a class="ra-button" href="#play">继续这一局</a></div>');
      return;
    }
    players=2;selectedCoach=CoachTable.find(opponent)?opponent:null;
    newGame();
    if(opponent==='full-29'||opponent==='full-17')game.model=opponent;
    game.recipe={card:CoachEngine.validate(card),id};
    location.hash='play';
    shake();
  }
  function tests(){
    if(location.hash==='#benchmark'){
      BenchmarkView.render({app,icon,die,download,challenge:challengeCoach});
      return;
    }
    if(location.hash==='#rounds'){
      window.RoundView.render({app,icon,faceModel,challengeCoach});
      return;
    }
    if(location.hash==='#coaches'){
      window.CoachReport.render({app,icon,challenge:challengeCoach});
      return;
    }
    if(['arena','connect','season'].includes(route())){
      window.Practice.render({app,icon,die,download,inspectHand,modal,modelName,playRecipe});
      return;
    }
    if(location.hash==='#research'){
      window.DiceResearch.render({app,icon,download});
      window.Practice.link(app,true);
      return;
    }
    window.EvaluationView.render({app,lab,icon,modelName,download,testId,inspectHand,faceModel,
       set:id=>{testId=id;},openTrain:id=>{run=lab.runs.find(r=>r.id===id)||run;window.TrainingView.selectRun?.();location.hash='train';}});
    window.Practice.link(app,false);
  }
  function render(){
    const page=route(),which=tab(page);
    const coaching=navigation(page)==='arena';
    document.body.classList.toggle('guided',coaching);
    $('.lab-guide').lastChild.textContent=coaching?'AI 接入':'研究方法';
    document.body.dataset.screen=which;syncMusic();
    document.querySelector('meta[name=theme-color]').content=which==='play'?'#0a1820':'#f5f7fa';
    app.replaceChildren();
    if(location.hash==='#coach'){
      window.FirstGame.render({app,room,icon,die,cue,announce});
      return;
    }
    ({play,replay,train,tests,lens})[which]();
  }
  function replayData(g){
    if(g.coach)return {...g,decisions:[...g.history,0].map((action,i)=>({
      seat:i%2,actor:i%2===g.seat?'human':'coach',action,actionText:NextMove.text(action),
      trace:g.coachTrace?.[i]||null
    })),description:'coach 是本局开始时的教练快照。trace 在真人回合记录示范，教练回合记录实际出招的选择概率。0 代表开骰。'};
    if(g.n>2)return {...g,rules:{players:g.n,dice:5,faces:6,min_bid:g.n+1,mode:'cancel'},
      seats:g.hands.map((_,p)=>({seat:p,name:handLabel(g,p),threshold:threshold(slot(g,p))})),
      decisions:[...g.history,0].map((action,i)=>({seat:i%g.n,action,actionText:label(action)})),
      description:'座位从先手 0 起顺时针排列，seat 为真人座位。每行 decisions 是实际行动，最后一条 0 为开骰。'};
    const decisions=[...g.history,0].map((action,i)=>{
      const seat=i%2,h=g.history.slice(0,i),hand=g.hands[seat],human=!g.demo&&g.seat===seat;
      const {value,probs}=engine.infer(g.model,hand,h,seat);
      return {seat,action,actionText:label(action),actor:human?'human':'model',modelRole:human?'reference':'policy',
        modelValue:value,modelProbs:probs,callWinProb:window.DiceBelief.audit(g.model,hand,h,g.demo||human)};
    });
    return {...g,policy:byId(g.model),decisions,
      description:'0 代表开骰，其余动作编号 = (数量 − 1) × 6 + 点数。真人回合模型只供参照。callWinProb 是行动方直接开骰的胜率，真人为对手时不估算后验。'};
  }
  function download(filename,data){
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
    a.download='DiceLab-'+filename+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
  }
  function modal(title,body){
    dialog.innerHTML='<div class="v-row"><h2 id="dialog-title">'+title+'</h2><button class="icon-only" data-cmd="close" aria-label="关闭">'+icon('close')+'</button></div>'+body;
    if(!dialog.open)dialog.showModal();
    dialog.scrollTop=0;
  }
  function rules(){
    const n=tab()==='replay'&&rp?rp.n:players;
    modal('简版 · '+n+' 人桌','<div class="rules"><a class="go-practice" href="#coach">AI 教我玩一局</a><h3>每人五颗骰子</h3><p>开局前可以选 2 至 6 人。轻点快摇，或按住下方骰盅晃动。每人只看自己的牌，叫的是全桌的总数。右上角音符可以打开爵士乐，喇叭控制全部声音。</p>'+
      '<h3>至少 '+(n+1)+' 个起叫</h3><p>按顺时针叫骰。数量不变就要提高点数，数量增加时任选点数。最高叫到 '+5*n+' 个 6，下一家只能开。</p>'+
      '<h3>1 点是万能骰</h3><p>叫其他点数时，1 也算在内。有人叫过 1，从这次叫骰起直到本局结束，1 只代表自己。选点数时，手里能算上的骰子会高亮。</p>'+
      '<h3>不信上家就开</h3><p>全桌实际数量达到上家叫的数量，上家赢，否则开骰者赢。'+(n===2?'双人桌随机先手。开局前点「选对手」，按难度选一档。想看教练示范，可以点「指定教练」。':'仅这两人得失 1 分，其余人 0 分。首局你先叫，之后顺时针轮换先手。电脑使用固定概率策略。')+'</p>'+
      '<h3>下一步建议</h3><p>轮到你时，灯泡旁会显示具体叫法或开骰。普通双人桌会估算各招胜率。教练桌显示它拿到你的骰子时最常选的一招，点开能看理由。多人桌用 50% 门槛的概率打法作参考。填入后仍要自己确认，点 × 可以收起。</p><p class="small">用数字键 1～6 选点，上下方向键调整数量。本机一人操作，按人数分别计分。结束后可回放最近 50 局。当前简版不含斋飞和豹子加成。</p></div>');
  }
  function models(){
    if(game.n!==2||(!game.done&&phase!=='ready'))return;
    DiceLevels.show(game.model,{modal,icon,die});
  }
  function selectDifficulty(rank){
    const tier=DiceLevels.tiers.find(t=>t.rank===rank);
    if(!tier||game.n!==2||(!game.done&&phase!=='ready'))return;
    const id=tier.pick;
    if(!byId(id)&&!CoachTable.find(id))return;
    DiceLevels.remember(tier);
    selectedCoach=CoachTable.find(id)?.id||null;
    if(!selectedCoach)selected=id;
    dialog.close();
    cue('seat');
    if(game.done||game.model!==id)newGame();
    announce('已选择'+tier.name+'难度。');
    $('.level-key')?.focus({preventScroll:true});
  }
  // Count only what the player can already see. A proposed 1 has no effect on
  // the public wildcard state until the bid is actually made.
  function previewFace(picked){
    const wild=table.wild(game.history);
    const support=v=>v===point||(point>1&&wild&&v===1);
    const dice=game.hands[game.seat];
    const badge=$('.salon .wild');
    const warn=point===1&&wild;
    badge.classList.toggle('caution',warn);
    badge.innerHTML=die(1)+(warn?'叫 1 将取消万能':wild?'万能':'仅算 1');
    document.querySelectorAll('.salon .local .piece').forEach((el,i)=>{
      el.classList.toggle('supports',picked&&support(dice[i]));
    });
    if(picked&&point){
      const total=dice.filter(support).length;
      announce('准备叫 '+quantity+' 个 '+point+'，你手上有 '+total+' 个。'+(warn?'叫 1 后本局取消万能。':''));
    }
  }
  function updateControls(cmd,arg){
    if(phase!=='bids'||game.done||busy)return;
    if(cmd==='face')point=Number(arg);
    else {quantity+=cmd==='add'?1:-1;pickFace();}
    $('#actions').innerHTML=actions();
    previewFace(true);
    const control=$('#actions [data-cmd="'+cmd+'"]'+(arg?'[data-arg="'+arg+'"]':''));
    if(control&&!control.disabled)control.focus({preventScroll:true});
    cue('select');
  }
  document.addEventListener('click',e=>{
    const btn=e.target.closest('[data-cmd]');
    if(!btn||btn.disabled)return;
    if(tab()==='lens'&&app.contains(btn))return;
    const {cmd,arg}=btn.dataset;
    if(cmd!=='sound')cupAudio('unlock');
    switch(cmd){
      case 'expand':toggleScreen();break;
      case 'jazz':
        if(!sound){
          sound=true;soundIcon();cupAudio('unlock');
          try{localStorage.setItem('diceLab.cupSound','on');}catch{}
        }
        music=!music;syncMusic();break;
      case 'recent':case 'history':showHistory();break;
      case 'scout':scout();break;
      case 'lobby':if(game.done){cue('seat');newGame();}break;
      case 'size':{
        const n=Number(arg);
        if(!['ready','result'].includes(phase)||players===n||![2,3,4,5,6].includes(n))break;
        players=n;cue('seat');
        try{localStorage.setItem('diceLab.tableSize',String(n))}catch{}
        newGame();announce('已换到 '+n+' 人桌，'+(n+1)+' 个起叫。');
        $('[data-cmd="size"][aria-pressed=true]')?.focus({preventScroll:true});break;
      }
      case 'sound':sound=!sound;if(!sound)music=false;soundIcon();syncMusic();if(sound){cupAudio('unlock');cue('seat');}else window.CupSound?.stop();try{localStorage.setItem('diceLab.cupSound',sound?'on':'off');}catch{}break;
      case 'shake':if(phase==='ready')shake();break;
      case 'model-example':
        if(byId(arg)){
          exampleId=arg;exampleFirst=17;
          modal(modelName(arg),explain(arg));
        }
        break;
      case 'policy-help':policyHelp();break;
      case 'example':exampleFirst=Number(arg);$('.policy-example').outerHTML=explain(exampleId);$('[data-cmd=example][aria-pressed=true]').focus({preventScroll:true});break;
      case 'guide':if(route()==='benchmark'){modal('如何读大师体检',BenchmarkView.methods());break;}if(route()==='connect'){
        const guide=$('.trk-help');guide.open=true;guide.scrollIntoView({block:'start'});
      }else if(['arena','season'].includes(route()))location.hash='connect';else if(route()==='rounds')modal('循环赛怎么算分','<div class="rules"><p>每位 AI 与其余 15 位各打 10 万局，一半先手、一半后手。每 100 局重新开始学习，所有场次都计分。</p><p>每位 AI 的胜率等于总胜场除以 150 万。矩阵从行看向列，表示左边的 AI 赢了上方对手多少次。五档视图只筛选对阵，不改变总排名。</p></div>');else if(location.hash==='#research')modal('如何读自主研究',window.DiceResearch.guide());else modal('如何读这组实验',window.EvaluationView.guide());break;
      case 'rules':rules();break;
      case 'odds-help':oddsHelp();break;
      case 'close':dialog.close();break;
      case 'coaches':chooseCoach();break;
      case 'pick-coach':challengeCoach(arg);break;
      case 'models':models();break;
      case 'difficulty':selectDifficulty(Number(arg));break;
      case 'face':case 'add':case 'sub':updateControls(cmd,arg);break;
      case 'challenge':case 'raise':{
        if(phase!=='bids'||game.done||busy)return;
        const a=cmd==='challenge'?0:bid(quantity,point);
        if(!optionsFor(game).includes(a))return;
        if(!a){openCup();break;}
        cue('raise');move(game,a);advance();break;
      }
      case 'new':if(game.done)newGame(true);break;
      case 'review':rp=game;step=game.history.length;if(game.n>2)step++;else if(game.coach?step%2!==game.seat:step%2===game.seat)step--;view='moving';location.hash='replay';break;
      case 'demo':demo();break;
      case 'export':download('game-'+rp.created,replayData(rp));break;
      case 'trace':download('train-'+run.id,run);break;
      case 'try-sample':inspectHand({model:arg,tab:'move',sample:true});break;
      case 'focus-model':break;
      case 'matches':download('matches',lab.matches);break;
      case 'prev':case 'next':case 'step':step=cmd==='step'?Number(arg):step+(cmd==='next'?1:-1);replay();break;
      case 'metric':metric=arg;train();break;
      case 'open-run':window.TrainingView.selectRun?.();run=lab.runs[Number(arg)];train();scrollTo(0,0);break;
    }
  });
  document.addEventListener('change',e=>{
    if(tab()==='lens')return;
    const {id,value}=e.target;
    if(id==='game-id'){rp=allGames()[+value];step=rp.example!=null?3:0;view='moving';replay();}
    if(id==='progress'){step=+value;replay();}
    if(id==='view'){view=value;replay();}
    if(id==='run'){window.TrainingView.selectRun?.();run=lab.runs.find(r=>r.id===value);train();}

  });
  dialog.addEventListener('click',e=>{
    if(e.target!==dialog)return;
    const rect=dialog.getBoundingClientRect();
    if(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom)dialog.close();
  });
  document.addEventListener('keydown',e=>{
    if(dialog.open||document.querySelector('dialog.nm-dialog[open]')||e.target.matches('input,select,textarea'))return;
    if(tab()==='play'){
      if(location.hash==='#coach'||e.repeat||e.altKey||e.ctrlKey||e.metaKey||e.target.closest('a'))return;
      if(!e.target.closest('button')&&e.code==='Space'&&['ready','result'].includes(phase)){
        e.preventDefault();if(game.done)newGame(true);else shake();
      }else if(phase==='bids'&&!busy){
        if(/^[1-6]$/.test(e.key))$('[data-cmd=face][data-arg="'+e.key+'"]')?.click();
        if(e.key==='ArrowUp'||e.key==='ArrowDown'){e.preventDefault();$(e.key==='ArrowUp'?'[data-cmd=add]':'[data-cmd=sub]')?.click();}
      }
      return;
    }
    if(tab()!=='replay'||!rp||e.target.matches('button[data-branch]'))return;
    if(e.key==='ArrowLeft'&&step>0){step--;replay();}
    if(e.key==='ArrowRight'&&step<=rp.history.length){step++;replay();}
  });
  window.addEventListener('hashchange',()=>{held=null;if(tab()!=='play')window.CupSound?.stop();else if(phase!=='ready')cupAudio('unlock');if(dialog.open)dialog.close();render();scrollTo(0,0);});
  document.body.dataset.screen=tab();
  soundIcon();game=makeGame();render();
})();
