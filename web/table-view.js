// Display positions are clockwise from the person playing. Records use opener-first seat numbers.
window.createTableView = ({icon, die, label, bidIcon, diceRow, handLabel, threshold, arc}) => {
  const layout = {
    3: [[50,79],[24,26],[76,26]],
    4: [[50,79],[16,44],[50,20],[84,44]],
    5: [[50,79],[15,56],[31,21],[69,21],[85,56]],
    6: [[50,79],[15,59],[19,25],[50,18],[81,25],[85,59]]
  };
  const order = (g,k) => (g.seat+k)%g.n;
  const amount = v => (v>0?'+':'')+v;
  function selector(n,locked) {
    return `<div class="table-bar">
      <div class="player-picker" role="group" aria-label="选择同桌人数">
       <strong>同桌人数</strong>
       <div>${[2,3,4,5,6].map(k=>`<button data-cmd="size" data-arg="${k}" aria-pressed="${k===n}" ${locked?'disabled':''}>${k}<span> 人</span></button>`).join('')}</div>
      </div>
      <div class="table-desc">${locked?'本局结束后可切换人数':(n===2?'你与训练好的 AI 对战':'你和 '+(n-1)+' 位概率型对手')}<span>${n*5} 颗骰子 · ${n+1} 个起叫</span></div>
    </div>`;
  }
  function lobby(g,scores){
    return `<div class="roster"><div class="v-row"><h2>本桌玩家</h2><span>顺时针叫骰</span></div>
    <div class="players-list">${layout[g.n].map((_,k)=>{
      const p=order(g,k);
      return `<div class="participant slot-${k}"><span class="likeness guest-${k}"></span>
        <div><b>${handLabel(g,p)}</b>${p===0?'<em>先手</em>':''}<small>${k?'开骰门槛 '+Math.round(threshold(k)*100)+'%':'你的骰盅在下方'}</small></div>
        <strong>${amount(scores[k])} 分</strong></div>`;
    }).join('')}</div>
    <p>电脑根据自己的骰子估计上一次叫骰成立的概率。低于门槛就开，否则优先叫最有把握的数量和点数。</p>
    <p>开骰者和上家决胜。赢家加 1 分，输家扣 1 分，其他人计 0 分。</p></div>`;
  }
  function board(g,{phase,number,replay,step,view}){
    const h=replay?g.history.slice(0,step):g.history, last=h[h.length-1];
    const done=replay?step>g.history.length:g.done;
    const wild=DiceTable.wild(h), current=h.length%g.n, opening=!replay&&phase==='opening';
    const intro=!replay&&['ready','shaking','lifting'].includes(phase);
    const actor=handLabel(g,current), prev=last?handLabel(g,(h.length-1)%g.n):'';
    const total=done?g.count:0, f=last?(last-1)%6+1:0;
    let mid;
    if(done)mid=`<strong>${handLabel(g,g.winner)} 获胜</strong><p>实有 ${total} 个 ${f}</p><p>${total>=Math.ceil(last/6)?'叫骰成立':'叫骰不成立'}</p>`;
    else if(intro){
      mid=phase==='ready'?`<button class="cast" data-cmd="shake">${icon('play',20)}摇骰开局</button><p>按住下方骰盅晃动</p>`:
        '<strong>'+(phase==='shaking'?'摇骰中…':'看你的骰子')+'</strong>';
    }else if(opening)mid=`<strong>${actor} 开骰</strong>${bidIcon(last)}`;
    else if(!last)mid=`<strong>${actor} 先叫</strong><p>至少 ${g.n+1} 个</p>`;
    else mid=`<p>${prev} 叫了</p>${bidIcon(last)}<p class="next-actor">轮到 ${actor}</p>`;
    function player([x,y],k){
      const p=order(g,k), me=k===0;
      const lift=!replay&&(me?phase==='lifting':opening);
      const show=done||(replay?(view==='both'||p===(view==='moving'?current:Number(view))):(me&&!intro));
      const focus=!done&&!intro&&p===current;
      const status=done?(p===g.winner?'won':p===g.loser?'lost':''):focus?'active-seat':'';
      let badge=handLabel(g,p);
      if(done&&g.rewards[p])badge+=' '+amount(g.rewards[p]);
      else if(!done&&intro&&p===0)badge+=' · 先手';
      else if(opening&&focus)badge+=' · 开';
      const vessel=()=>DiceCups.cup(me,me&&phase==='ready'&&!replay,k);
      let content;
      if(lift)content=`<div class="casting ${me?'mine':'rival'}"><div class="rolling-dice" aria-hidden="true">${DiceCups.solids(g.hands[p],die)}</div>${vessel()}</div>`;
      else content=show?diceRow(g,p,false,done):vessel();
      return `<div class="place ${me?'local':'guest'} slot-${k} ${status}" data-slot="${k}" style="--x:${x}%;--y:${y}%;--lag:${[0,45,15,65,30,80][k]}ms;--index:${k}">${content}
        <div class="nametag">${focus?'<i></i>':''}${badge}</div></div>`;
    }
    return `<section class="felt crowd n${g.n} ${replay?'replaying':phase} ${done?'settled':''}" aria-label="${g.n} 人骰桌">
      <div class="rim"></div>${arc}<div class="arc-bottom">${arc}</div>
      <div class="corners"><span>${replay?'对局回放':'第 '+number+' 局'}</span><span class="wild ${wild?'':'off'}">${die(1)}${wild?'万能':'仅算 1'}</span></div>
      ${layout[g.n].map(player).join('')}
      <div class="table-center"><div class="claim">${mid}</div></div></section>`;
  }
  return {selector,board,lobby,amount};
};
