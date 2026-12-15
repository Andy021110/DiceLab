// The live room is a view of the same game used by the referee and replay.
// Portraits follow chairs, not the rotating opener. No unrevealed values go into the DOM.
window.createDiceRoom = ({icon,die,diceRow,bidIcon,slot,amount,face,count})=>{
  const names=['你','赤狐','绯羽','灰狼','夜豹','金枭'];
  const portrait=k=>`<span class="likeness guest-${k}" aria-hidden="true"></span>`;
  const name=k=>names[k];
  const title=(g,p)=>g.coach&&p!==g.seat?CoachTable.name(g.model):name(slot(g,p));
  const faceOf=(g,p)=>portrait(g.coach&&p!==g.seat?CoachTable.role(g.model)[0]:slot(g,p));

  // Cup, character and name use the same chair anchor around the curved rail.
  const seats={
    2:[[50,83],[50,42]],
    3:[[50,83],[29,43],[71,43]],
    4:[[50,83],[19,45],[50,42],[81,45]],
    5:[[50,83],[14,46],[38,42],[62,42],[86,46]],
    6:[[50,83],[11,46],[30.5,43],[50,42],[69.5,43],[89,46]]
  };
  function guests(g,phase){
    return seats[g.n].slice(1).map(([x,y],j)=>{
      const p=(g.seat+j+1)%g.n,body=g.coach?CoachTable.role(g.model)[0]-1:j;
      return `<div class="regular ${phase==='bids'&&g.history.length%g.n===p?'watching':''}" aria-hidden="true" style="--pos:${x}%;--rim:${y-5}%;--u:${body%3*50}%;--v:${body>=3?100:0}%;--delay:${-j*1.3}s"><span></span></div>`;
    }).join('');
  }
  function talk(g,phase,round){
    const h=g.history,idx=h.length-1,actor=h.length%g.n;
    if(g.n!==2)return '';
    const line=phase==='ready'&&g.coach?CoachTable.role(g.model)[2]:phase==='ready'?['第一次玩？我带你。','这局，你先猜。','老规矩，再来一盅？'][(round-1)%3]:
       phase==='shaking'?'听好了。':phase==='lifting'?'看好你的骰子。':
       g.done?(g.winner===g.seat?'这局算你厉害。':'再给你一次机会。'):
       phase==='opening'?(actor===g.seat?'那就揭盅吧。':'我开！'):
       actor!==g.seat?'让我想想…':idx<0?'你先叫，我跟。':`我叫 ${count(h[idx])} 个 ${face(h[idx])}。`;
    return `<div class="speech" aria-hidden="true">${line}</div>`;
  }
  function recent(g,phase){
    if(!['bids','opening','result'].includes(phase)||!g.history.length)return '';
    return `<aside class="recent"><button data-cmd="recent">最近叫骰 ${icon('next',14)}</button>`+
      g.history.map((a,i)=>`<div>${faceOf(g,i%g.n)}<b>${title(g,i%g.n)}</b>${bidIcon(a)}</div>`).slice(-3).join('')+'</aside>';
  }
  const flourish=`<svg class="inlay" viewBox="0 0 180 24" aria-hidden="true"><path stroke="currentColor" fill="none" d="M1 12h125m-90-4h78l9 4-9 4H36m96-4 13-7 13 7-13 7z"/><path fill="currentColor" d="m124 12 4-3 4 3-4 3zm15 0 6-3 6 3-6 3zm20 0q9-1 10-11 1 10 11 11-10 1-11 11-1-10-10-11Z"/></svg>`;
  const motif=content=>`<div class="motif">${flourish}${content}${flourish}</div>`;
  const mark=`<h1 aria-label="吹牛骰"><span class="visually-hidden">吹牛骰</span></h1>`;
  const orn=`<svg class="cloth-lines" viewBox="0 0 1200 700" preserveAspectRatio="none" aria-hidden="true">
    <g stroke="currentColor" fill="none">
      <path d="M-80 404 Q120 225 600 226T1280 404 M-80 409 Q120 230 600 231T1280 409"/>
      <path stroke-dasharray="1 9" stroke-width="3" d="M-80 416 Q120 237 600 238T1280 416"/>
      <path d="M-20 508Q252 641 600 632T1220 508M-20 514Q252 647 600 638T1220 514" />
      <path d="M-20 500Q252 633 600 624T1220 500" stroke-dasharray="1 9" stroke-width="3"/>
    </g></svg>`;
  const dust='<div class="flecks" aria-hidden="true">'+Array.from({length:17},(_,i)=>`<i style="--px:${(i*71+7)%100}%;--py:${(i*17+1)%38}%;--delay:${-i*2.14}s;--dur:${8+(i*7)%6}s"></i>`).join('')+'</div>';
  function mid(g,phase,waiting){
    const h=g.history,last=h[h.length-1], actor=h.length%g.n,me=g.seat===actor;
    if(g.done){
      const success=g.count>=count(last), winner=title(g,g.winner), hero=g.winner===g.seat;
      const status=hero?'你赢了':winner+' 获胜';
      return `<div class="verdict ${hero?'victory':''}">${motif('<strong>'+status+'</strong>')}<p>叫了 ${count(last)} 个 ${face(last)}<span>·</span>实有 <b>${g.count}</b> 个</p>
      <small>${title(g,g.caller)}开${title(g,g.bidder)}，${success?'叫骰成立':'叫骰不成立'}</small></div>`;
    }
    if(phase==='ready'&&g.coach)return `<div class="splash-title">${motif(mark)}<p>每人五骰　·　3 个起叫</p></div>
      <div class="start-choices ct-start">
        <button class="cast" data-cmd="shake">${icon('shake',22)}${g.coach.guided?'跟练 · '+CoachTable.name(g.model):'和'+CoachTable.name(g.model)+'对练'}</button>
        ${g.coach.bench?`<a href="#benchmark" class="start-lesson">${icon('grid',20)}换专项陪练</a>`:`<a href="#coach" class="start-lesson">${icon('book',22)}先学规则</a>`}
      </div>`;
    if(phase==='ready')return `<div class="splash-title">${motif(mark)}<p>每人五骰　·　${g.n+1} 个起叫</p></div>
      <div class="start-choices">
        <a href="#coach" class="start-lesson">${icon('book',22)}AI 教我玩一局</a>
        <button class="cast" data-cmd="shake" aria-label="直接开玩，摇骰开局">${icon('shake',22)}直接开玩</button>
      </div>`;
    if(phase==='shaking')return `<div class="soundwave" aria-hidden="true">${'<i></i>'.repeat(9)}</div><strong>摇骰中</strong>`;
    if(phase==='lifting')return '<strong>看你的骰子</strong>';
    if(phase==='opening')return `<strong>${title(g,actor)}开骰</strong>${bidIcon(last)}`;
    if(!last)return `${motif('<strong>'+title(g,actor)+'先叫</strong>')}<p>至少 ${g.n+1} 个起叫</p>`;
    return `<p class="speaker">${title(g,(actor+g.n-1)%g.n)} 叫了</p>${motif(bidIcon(last))}
      <p class="now ${me?'your-turn':''}">${me?'轮到你了':title(g,actor)+' 思考中'}${waiting?'<i>…</i>':''}</p>`;
  }
  function felt(g,phase,round,waiting){
    const h=g.history,actor=h.length%g.n, group=g.n>2;
    const intro=['shaking','lifting','ready'].includes(phase);
    const wild=DiceTable.wild(h);
    function place([x,y],k){
      const p=(g.seat+k)%g.n, local=!k, lift=local?phase==='lifting':phase==='opening';
      const focus=!intro&&!g.done&&p===actor;
      const status=g.done?(p===g.winner?'won':p===g.loser?'lost':''):focus?'active-seat':'';
      const cup=()=>DiceCups.cup(local,local&&phase==='ready',group?k:0);
      const hand=lift?`<div class="casting ${local?'mine':'rival'}"><div class="rolling-dice" aria-hidden="true">${DiceCups.solids(g.hands[p],die)}</div>${cup()}</div>`:
        (g.done||(local&&!intro))?diceRow(g,p,false,g.done):cup();
      const offset=g.done&&g.rewards[p]?' '+amount(g.rewards[p]):'';
      const label=title(g,p)+offset;
      const tier=group?null:DiceLevels.of(g.model);
      const locked=phase!=='ready'&&!g.done;
      const tag=local?'':group?`<div class="nametag" aria-label="电脑 ${label}">${portrait(k)}<b>${label}</b></div>`:
        `<button class="nametag opponent" data-cmd="models" ${locked?'disabled':''} aria-label="${locked?'':'选对手，'}${label}，${tier.name}${tier.rank?'难度':''}">
          ${faceOf(g,p)}<span><b>${label} <em>AI</em></b><small class="level-badge">${tier.name}${DiceLevels.stars(tier.rank)}</small></span>${icon('down',14)}
        </button>`;
      return `<div class="place ${local?'local south':'guest north'} ${status} slot-${k}" data-slot="${k}" style="--x:${x}%;--y:${y}%;--cy:${y}cqh;--lag:${[0,45,15,65,30,80][k]}ms">
       ${tag}${hand}</div>`;
    }
    return `<section class="felt salon n${g.n} ${group?'party':'duel'} ${phase} ${g.done?'settled':''}" aria-label="${g.n} 人骰桌">
      <div class="scenery"><div class="rain"></div></div>${orn}${dust}${guests(g,phase)}${talk(g,phase,round)}${recent(g,phase)}
      <div class="corners"><span class="round">第 ${round} 局<span>${g.n} 人桌</span></span>
        <span class="wild ${wild?'':'off'}">${die(1)} ${wild?'万能':'仅算 1'}</span></div>
      ${seats[g.n].map(place).join('')}
      <div class="table-center"><div class="claim">${mid(g,phase,waiting)}</div></div>
    </section>`;
  }
  function dock(g,phase,points,session,selector,actions){
    const start=['ready','shaking','lifting'].includes(phase), group=g.n>2;
    const score=group?`<div class="score points"><span>本桌积分</span> <b>${amount(points[0])}</b></div>`:
      `<div class="score"><b>${session.win}</b><em>∶</em><b>${session.loss}</b><span>${title(g,1-g.seat)}</span></div>`;
    const person=`<div class="player-stamp">${portrait(0)}<div><strong>你</strong>${score}</div></div>`;
    const rivals=`<button class="room-key ${group?'':'level-key'}" data-cmd="scout" ${phase!=='ready'?'disabled':''}>${icon(group?'users':'bot',19)}${group?'本桌玩家':'选对手'}${icon('next',14)}</button>`;
    const recap=`<button class="room-key" data-cmd="history">${icon('list',20)}叫骰记录<em>${g.history.length+Number(g.done)}</em></button>`;
    const controls= start? selector(g.n,phase!=='ready') : phase==='opening'?'<div class="counting">正在揭盅…</div>':
      '<div id="actions">'+actions()+'</div>';
    return `<section class="deck ${start?'setup':g.done?'over':'ingame'}">${person}${controls}
      <div class="desk-tools">${start?rivals:recap}${g.done?'<button class="swap" data-cmd="lobby">'+icon('users',17)+'换桌</button>':''}</div></section>`;
  }
  return {felt,dock,portrait,name,title,faceOf};
};
