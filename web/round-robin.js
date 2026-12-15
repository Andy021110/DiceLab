/* Archived all-play-all tournament. No simulator or user submissions run here. */
window.RoundView=(()=>{
  'use strict';
  const fmt=n=>n.toLocaleString('zh-CN'), fixed=(n,k=2)=>n.toFixed(k), pct=n=>fixed(n)+'%';
  const rate=(wins,n)=>100*wins/n;
  const key=(a,b)=>a+'/'+b;

  // In the reverse view, B started exactly when A played second.
  function pairMap(pairs){
    const map=new Map();
    for(const {a,b,winsA,winsB,games,firstWinsA,secondWinsA,loA,hiA} of pairs){
      const put=(left,right,wins,first,second,lo,hi)=>map.set(key(left,right),
        {left,right,wins,games,first,second,lo,hi,pct:rate(wins,games)});
      put(a,b,winsA,firstWinsA,secondWinsA,loA,hiA);
      put(b,a,winsB,games/2-secondWinsA,games/2-firstWinsA,100-hiA,100-loA);
    }
    return map;
  }
  // Show the example whose weakest edge has the highest lower bound.
  // Picking the example after looking at all pairs makes it descriptive only.
  function cycle(ids,match){
    let found=null,highest=-Infinity;
    ids.forEach((a,i)=>{
      for(const b of ids.slice(i+1))for(const c of ids.slice(i+1)){
        if(b===c)continue;
        const edges=[match(a,b),match(b,c),match(c,a)];
        if(edges.some(e=>e.pct<=50))continue;
        const score=Math.min(...edges.map(e=>e.lo));
        if(score>highest){highest=score;found=edges;}
      }
    });
    return found;
  }
  function heat(p){
    const t=Math.min(1,Math.abs(p-50)/20)**.77;
    const rgb=(p<50?[177,72,21]:[29,79,197]).map((x,i)=>Math.round([244,247,251][i]*(1-t)+x*t));
    return `background:rgb(${rgb.join(',')});color:${t>.69?'white':p<50?'#542405':'#0f2858'}`;
  }

  function render({app,icon,faceModel,challengeCoach}){
    const data=window.RoundScores;
    if(!data?.pairs||data.pairs.length!==120||data.rows?.length!==16){
      app.innerHTML='<div class="ra-surface rr-alert">尚未载入完整的循环赛成绩。<a href="#tests" class="ra-link">返回实验结果</a></div>';
      return;
    }
    const {rows,total,gamesPerPair,pairs,size,series}=data;
    const ids=rows.map(r=>r.id), group=[...DiceLevels.archivedPicks].reverse();
    const index=pairMap(pairs),match=(a,b)=>index.get(key(a,b));
    const role=id=>CoachTable.find(id)?.name||'赤狐';
    const model=id=>LAB.models.find(m=>m.id===id)?.label||role(id)+'教练';
    const rank=id=>String(ids.indexOf(id)+1).padStart(2,'0');
    const level=id=>DiceLevels.of(id).name;
    const full=id=>`${rank(id)} · ${role(id)} · ${level(id)}`;
    const entry=id=>`${rank(id)} ${role(id)}`;
    const meets=id=>ids.filter(other=>other!==id).map(other=>match(id,other));
    const beaten=id=>meets(id).filter(m=>m.pct>50).length;
    const baseline=[...rows].sort((a,b)=>b.baselinePct-a.baselinePct);
    const trio=cycle(ids,match);
    const top=rows[0],rivals=ids.length-1,unbeaten=ids.filter(id=>beaten(id)===rivals);
    const old=match('full-17','two-43');
    const adjusted=group.includes('coach-read')&&!group.includes(old.right);
    let all=false,[a,b]=group;
    const label=id=>all?entry(id):level(id);
    const bar=(num,cls)=>`<span class="rr-meter ${cls}"><i style="width:${pct(num)}"></i></span>`;
    const scoreCell=(num,cls)=>`<td><div class="rr-compare">${bar(num,cls)}<b>${pct(num)}</b></div></td>`;
    const ranking=rows.map((r,i)=>`<tr data-rr-row="${r.id}">
      <th scope="row"><span class="rr-index">${rank(r.id)}</span><strong>${role(r.id)}</strong>
        <small>${level(r.id)}${group.includes(r.id)?'代表':''}</small><span class="rr-id">${model(r.id)}</span></th>
      ${scoreCell(r.pct,'rr-blue')}${scoreCell(r.baselinePct,'rr-green')}
      <td class="rr-extra">${beaten(r.id)} / ${rivals}</td>
      <td class="rr-extra">${fmt(r.wins)}</td>
      <td><button class="ra-link" data-rr-opponent="${r.id}" aria-label="查看第 ${i+1} 名最难赢的对手">对阵${icon('next',14)}</button></td>
    </tr>`).join('');
    const example=trio?`<section class="ra-surface rr-circle">
      <div class="ra-title"><h2>谁能克制谁？</h2><small>数字为循环赛名次</small></div>
      <div class="rr-links">${trio.map(m=>`<button data-rr-link="${key(m.left,m.right)}"><span>${entry(m.left)} 对 ${entry(m.right)}</span>
        <b>${pct(m.pct)}${icon('next',15)}</b></button>`).join('')}</div>
      <p class="lab-hint">每组左边的 AI 都赢了超过半数的对局，三位 AI 互有克制。点任意一组看详情。${trio.some(m=>m.lo<=50)?'其中有差距可能来自抽样波动。':''}这是赛后从所有组合中选出的例子，只描述本次结果。</p>
    </section>`:'';
    app.innerHTML=`<div class="rr">
      <div class="research-banner">
        <div><h1>AI 全员循环赛</h1>
        <p>历史成绩 · ${ids.length} 位内置 AI 两两交手，每组 ${fmt(gamesPerPair/10000)} 万局，共 ${fmt(total/10000)} 万局。</p></div>
        <div class="ra-tools"><a class="ra-button" href="#tests">${icon('prev',16)}实验结果</a>
          <a class="ra-button" href="#coaches">新大师成绩</a><a class="ra-button solid" href="#connect">复制参赛指令${icon('arrow',16)}</a></div>
      </div>
      <div class="rr-summary">
        <div>${icon('flag',17)}<span><strong>${role(top.id)}</strong> 总胜率第一，赢了 <strong>${pct(top.pct)}</strong>。${unbeaten.length===1?`只有 <strong>${role(unbeaten[0])}</strong> 对 ${rivals} 位对手的胜率都过半。`:''}</span></div>
        <button class="ra-link" data-rr-jump>看总榜 ${icon('down',15)}</button>
      </div>
      <div class="rr-split">
        <section class="ra-surface rr-plot">
          <div class="ra-title"><h2>两两交手胜率</h2>
            <div class="ra-tabs" role="group" aria-label="查看范围">
              <button data-rr-mode="tiers" aria-pressed="true">五档代表</button>
              <button data-rr-mode="all" aria-pressed="false">全部 ${ids.length} 位</button>
            </div>
          </div>
          <p class="lab-hint rr-instructions"></p>
          <div class="rr-board"></div>
          <div class="rr-foot"><span>左侧 AI 的胜率（%）</span>
           <span class="ev-legend">≤ 30<i></i>50<i></i>≥ 70</span></div>
          ${adjusted?`<p class="rr-calibration">普通对原困难赢了 <button data-rr-link="${key(old.left,old.right)}">${pct(old.pct)}</button>，现由识招代表困难档。这批对局用于选档，仍需独立复测，真人体验可能不同。</p>`:''}
        </section>
        <aside class="ra-surface rr-inspect" aria-label="两位 AI 交手详情">
          <div class="ra-title"><h2>交手详情</h2><button class="ra-link" data-rr-swap>交换双方 ${icon('replay',16)}</button></div>
          <div class="rr-filters"></div><div class="rr-detail" aria-live="polite" aria-atomic="true"></div>
        </aside>
      </div>
      ${example}
      <section class="ra-surface rr-leaders" tabindex="-1">
        <div class="ra-title"><h2>循环赛总榜</h2><button data-rr-export class="ra-link">${icon('download',16)}导出 ${pairs.length} 组对阵</button></div>
        <p class="lab-hint">每位 AI 对其余 ${rivals} 位共打 ${fmt(top.games/10000)} 万局，按总胜率排名。对 5 位固定陪练的成绩来自此前每位 20,480 局的分档测试，单独对照。点「对阵」看谁最难赢。</p>
        <div class="rr-ranking"><table aria-label="按循环赛胜率从高到低排列"><thead><tr>
          <th scope="col">排名与角色</th><th scope="col">循环赛胜率</th><th scope="col">对 5 位陪练</th>
          <th scope="col" class="rr-extra">占优对手数</th><th scope="col" class="rr-extra">循环赛胜局</th><th scope="col">详情</th>
        </tr></thead><tbody>${ranking}</tbody></table></div>
        <p class="lab-hint">${baseline[0].id===top.id?'本次循环赛和陪练测试的第一名相同。':`陪练测试第一名是 ${entry(baseline[0].id)}，在循环赛排第 ${ids.indexOf(baseline[0].id)+1}。`}对手变了，名次可能跟着变。出场次数相同，每一位对手的成绩权重相同。</p>
        <details><summary>比赛怎么算分？</summary>
          <p>共 ${fmt(pairs.length)} 组。每组 ${fmt(series)} 场，每场 ${size} 局，每局轮换先手。每场开始时清空对手记忆，从第一局起统计，摸底阶段也计分。AI 只能用自己的骰子、公开叫法和规则允许的记忆。发牌种子为 ${data.seed}。</p>
          <p>一格的胜率等于行侧 AI 的胜局数除以这两位的交手局数。交换双方后，分母不变。按整场估算的 95% 区间只描述本次条件下的随机波动。占优对手数统计交手胜率超过 50% 的对手人数。</p>
          <p>这里只比较内置对手，成绩不会写入<a href="#season">投稿赛季榜</a>，也不能用来预测真人的胜率。牌桌难度参考了五位固定陪练的测试和本次循环赛。</p>
        </details>
      </section>
    </div>`;
    const root=app.querySelector('.rr'),q=s=>root.querySelector(s),board=q('.rr-board');
    const cells=new Map();
    const list=()=>all?ids:group;
    function grid(){
      const show=list();
      root.classList.toggle('rr-all',all);
      for(const button of root.querySelectorAll('[data-rr-mode]')){
        button.setAttribute('aria-pressed',String((button.dataset.rrMode==='all')===all));
      }
      q('.rr-instructions').textContent=all?
        '列号对应左侧名次。点任一格查看这一行的 AI 对上方对手赢了多少局。':
        '本场大师是初赛时的研判。横着读一行，点格子看双方各赢了几局。';
      const head=show.map(id=>`<th scope="col" data-rr-col="${id}" title="${full(id)}">${all?rank(id):level(id)}</th>`).join('');
      const body=show.map(left=>`<tr><th scope="row" data-rr-head="${left}" title="${model(left)}">${all?`<span>${rank(left)}</span>${role(left)} <small>${level(left)}</small>`:level(left)}</th>
        ${show.map(right=>{
          if(right===left)return '<td aria-label="同一位 AI">—</td>';
          const m=match(left,right),desc=`${label(left)} 对 ${label(right)}，胜率 ${pct(m.pct)}`;
          return `<td><button data-rr-pair="${key(left,right)}" aria-label="${desc}" title="${desc}" style="${heat(m.pct)}">${fixed(m.pct,1)}</button></td>`;
        }).join('')}</tr>`).join('');
      board.innerHTML=`<table aria-label="行对列的胜率，单位为百分比"><thead><tr><th>对手 →</th>${head}</tr></thead><tbody>${body}</tbody></table>`;
      cells.clear();
      for(const button of board.querySelectorAll('button'))cells.set(button.dataset.rrPair,button);
      q('.rr-filters').innerHTML=['本方','对手'].map((text,i)=>`<label class="ra-filter">
        <select data-rr-side="${i}" aria-label="选择${text}">${show.map(id=>`<option value="${id}">${all?full(id):level(id)+' · '+role(id)}</option>`).join('')}</select>
        ${icon('down',14)}</label>`).join('');
    }
    function detail(){
      const m=match(a,b),v=match(b,a),n=m.games/2,diff=rate(m.first-m.second,n);
      const score=(result)=>`<div><strong>${pct(result.pct)}</strong><span>${fmt(result.wins)} 胜</span></div>`;
      const seat=(text,wins)=>`<div class="rr-seat"><span>${text}</span>${bar(rate(wins,n),'rr-blue')}<b>${pct(rate(wins,n))}</b><small>${fmt(wins)} 胜</small></div>`;
      q('.rr-detail').innerHTML=`<div class="rr-scores">${score(m)}${score(v)}</div>
        <div class="rr-ratio"><i style="width:${pct(m.pct)}"></i></div>
        <p>${label(a)}胜率的 95% 区间为 ${pct(m.lo)} 至 ${pct(m.hi)}。</p>
        <div class="rr-starters"><b>${label(a)}先叫会更强吗？</b><small>各 ${fmt(n)} 局</small></div>
        ${seat('先叫',m.first)}${seat('后叫',m.second)}
        <p>${diff===0?'两种顺序的胜率相同。':`${diff>0?'先叫':'后叫'}时，胜率高 ${fixed(Math.abs(diff),3)} 个百分点。`}</p>
        <div class="rr-buttons">${[a,b].map(id=>`<button class="ra-button" data-rr-play="${id}">${icon('play',17)}挑战${label(id)}</button>`).join('')}</div>`;
    }
    function refresh(){
      const current=cells.get(key(a,b));
      for(const button of cells.values()){
        button.setAttribute('aria-pressed',String(current===button));
        button.tabIndex=current===button?0:-1;
      }
      for(const h of board.querySelectorAll('th'))h.classList.toggle('rr-active',h.dataset.rrCol===b||h.dataset.rrHead===a);
      q('[data-rr-side="0"]').value=a;
      q('[data-rr-side="1"]').value=b;
      detail();
      // Scroll only the matrix, keeping the document still on wide screens.
      const r=current.getBoundingClientRect(),box=board.getBoundingClientRect(),corner=board.querySelector('th');
      if(!all){board.scrollLeft=board.scrollTop=0;return;}
      if(r.right>box.right||r.left<box.left+corner.offsetWidth)board.scrollLeft+=r.left-box.left-(board.clientWidth-r.width)/2;
      if(r.bottom>box.bottom||r.top<box.top+corner.offsetHeight)board.scrollTop+=r.top-box.top-(board.clientHeight-r.height)/2;
    }
    function select(left,right,reveal=false){
      a=left;b=right;
      if(!all&&(!group.includes(a)||!group.includes(b))){all=true;grid();}
      refresh();
      if(reveal)q('.rr-inspect').scrollIntoView({block:'nearest'});
    }
    grid();refresh();
    root.onchange=e=>{
      if(e.target.dataset.rrSide==='0')select(e.target.value,e.target.value===b?a:b);
      if(e.target.dataset.rrSide==='1')select(e.target.value===a?b:a,e.target.value);
    };
    root.onclick=e=>{
      const button=e.target.closest('button');if(!button)return;
      const d=button.dataset;
      if(d.rrMode){
        all=d.rrMode==='all';
        if(!all&&(!group.includes(a)||!group.includes(b)))[a,b]=group;
        grid();refresh();
      }
      if(d.rrPair)select(...d.rrPair.split('/'),innerWidth<=970);
      if('rrSwap' in d)select(b,a);
      if('rrJump' in d){q('.rr-leaders').focus({preventScroll:true});q('.rr-leaders').scrollIntoView({block:'start'});}
      if(d.rrPlay)(CoachTable.find(d.rrPlay)?challengeCoach:faceModel)(d.rrPlay);
      if(d.rrOpponent||d.rrLink){
        const m=d.rrOpponent?meets(d.rrOpponent).sort((x,y)=>x.pct-y.pct)[0]:index.get(d.rrLink);
        if(!all){all=true;grid();}
        select(m.left,m.right);
        q('.rr-inspect').scrollIntoView({block:'start'});
      }
      if('rrExport' in d)exportCsv();
    };
    board.onkeydown=e=>{
      if(!e.target.dataset.rrPair||!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key))return;
      e.preventDefault();
      const show=list(),steps={ArrowLeft:[0,-1],ArrowRight:[0,1],ArrowUp:[-1,0],ArrowDown:[1,0]};
      const [di,dj]=steps[e.key];
      let i=show.indexOf(a),j=show.indexOf(b);
      do{i+=di;j+=dj;}while(i===j);
      if(!show[i]||!show[j])return;
      select(show[i],show[j]);
      cells.get(key(a,b)).focus({preventScroll:true});
    };
    function exportCsv(){
      const header=['本方编号','本方','对手编号','对手','总局数','本方胜局','对手胜局','本方胜率(%)','本方先叫胜局','本方后叫胜局','本方95%下界(%)','本方95%上界(%)'];
      const lines=pairs.map(p=>[p.a,model(p.a),p.b,model(p.b),p.games,p.winsA,p.winsB,p.pctA,p.firstWinsA,p.secondWinsA,p.loA,p.hiA]);
      const url=URL.createObjectURL(new Blob(['\ufeff',[header,...lines].map(row=>row.join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
      const link=document.createElement('a');
      link.href=url;link.download='DiceLab-循环赛-'+pairs.length+'组.csv';link.click();
      setTimeout(()=>URL.revokeObjectURL(url),1000);
    }
  }
  return {render};
})();
