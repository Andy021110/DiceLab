// A frozen, offline comparison. Playing a round never alters the benchmark.
window.CoachReport=(()=>{
 'use strict';
 const ids=['coach-read','coach-net','coach-guard','coach-scout'];
 const old=['trust','probability','full-17','skeptic','full-29'];
 const names={new:'四位教练平均',baseline:'原陪练平均',trust:'很少开骰',probability:'灰狼',skeptic:'常开骰', 'full-17':'赤狐 17','full-29':'赤狐 29'};
 const titles=['练习中途换招','练习识破虚张声势','练习跟叫或开骰','练习观察对手'];
 const intro=['它记住你每局的第一步。试着先一直叫 4 个 1，再换一种叫法。','它很会抓反复叫 4 个 1 的对手。试试看，偶尔骗它一次管用吗？','同样的骰子，它有时会跟，有时会开。你能看出这次该怎么选吗？','它先观察 32 局，再锁定打法。等它认定你的习惯后，试着变招。'];
 const fmt=x=>x.toFixed(2), pct=x=>fmt(x)+'%',delta=x=>(x>0?'+':'')+fmt(x);
 const role=id=>CoachTable.find(id);
 const name=id=>names[id]||role(id).name;
 const card=(id,i,icon)=>`<article class="cr-card">
    <div><span class="likeness guest-${CoachTable.role(id)[0]}"></span><div><h3>${name(id)}</h3><small>${role(id).track}</small></div></div>
    <b>${titles[i]}</b><p>${intro[i]}</p>
    <button data-ct-challenge="${id}">和${name(id)}玩一局 ${icon('arrow',16)}</button></article>`;
 const groupName=['五组平均','原五位陪练','其他固定对手','中途换招','先装后骗','对手也学'];
 function table(d,keys,phase,caption){
   const cols=groupName.map((l,i)=>`<th scope="col">${l}</th>`).join('');
   return `<div class="cr-scroll" tabindex="0" aria-label="${caption}，可横向查看"><table aria-label="${caption}"><thead><tr><th scope="col">角色</th>${cols}</tr></thead><tbody>${keys.map(key=>{
     const row=d.rows[key][phase].groups;
     return `<tr class="${key==='baseline'?'cr-old':key==='new'?'cr-new':''}"><th scope="row">${name(key)}</th>${row.map(([v,lo,hi])=>`<td title="95% 区间 ${pct(lo)} 至 ${pct(hi)}">${pct(v)}</td>`).join('')}</tr>`;
   }).join('')}</tbody></table></div>`;
 }
 function panel(d,phase){
   const lock=phase==='locked',r=d.rows,score=id=>r[id][phase].groups[0][0];
   const a=lock?'coach-scout':'new',[v,l,u]=r[a][phase].effect[0],x=score(a),base=score('baseline');
   const [,lo,hi]=d.compare['coach-net vs coach-read'][0];
   return `<p>${lock?'前 32 局只用来观察。从第 33 局开始，研判不再换打法。只有它按这个流程参赛，原陪练也只算后 96 局。':'开发测试从第 1 局起算分，摸底也算。研判在这里作对照，四位平均含研判。'}</p>
     <div class="cr-kpis"><div><span>${lock?'研判锁定后':'四位教练平均'}</span><strong>${pct(x)}</strong></div><div><span>原五位陪练平均</span><strong>${pct(base)}</strong></div>
       <div><span>胜率提高</span><strong>${delta(v)} <small>个百分点</small></strong></div>
       <div><span>败局减少</span><strong>${pct(v/(100-base)*100)}</strong></div></div>
     ${table(d,lock?[a,'baseline']:['new','baseline','coach-read','coach-scout','coach-net','coach-guard'],phase,'分组胜率')}
     <p class="cr-take">${lock?`研判碰到熟悉的对手能赢 ${pct(r[a].locked.groups[1][0])}，对手中途换招就只赢 ${pct(r[a].locked.groups[3][0])}。锁定得太早也有代价。`:
       `这五组里，识招平均赢得最多。遇到也会调整打法的对手，锐锋比识招高 ${fmt(d.compare['coach-net vs coach-read'][5][0])} 个百分点。`}</p>
     <details><summary>查看原陪练、误差范围和比赛规则</summary>
      ${table(d,old,phase,'原五位陪练的分组胜率')}
      <p>对原陪练平均的提升，配对 95% 区间为 ${delta(l)} 到 ${delta(u)} 个百分点。${lock?'':`锐锋减去识招的区间为 ${delta(lo)} 到 ${delta(hi)} 个百分点。原陪练表现最好的是「很少开骰」，四位教练平均比它高 ${fmt(d.compare['new vs trust'][0][0])} 个百分点。`}</p>
      <p>每种打法都打同样的 11 种场景，每种 32 场，每场 128 局，先后手轮换。每场重新认识对手。每组内各场景等权，五组再取平均。按整场配对估计波动，多次比较只作探索。</p>
      <p>前两组分别是原来的五位陪练、另两位旧模型加一位随机加叫的对手。二代训练用过这些风格，分数只反映已知环境。中途换招从第 65 局改打法。先装后骗从第 33 局起只叫 4 个 1。会学习的对手参考最近 80 局的输赢切换打法。</p>
      <p>若把「强 100 倍」理解为胜率比，当前是 ${fmt(x/base)} 倍。即使全赢，按这个基准也最多 ${fmt(100/base)} 倍。本轮只测双人简版，成绩无法直接套到多人或真人身上。</p>
     </details>`;
 }

 function trend(d,scene){
   const mask=scene==='mask',turn=mask?2:4,edge=48+turn*65;
   const x=i=>48+65*i+32.5,y=v=>212-v*1.95;
   const lines=[['coach-read','#1059ba'],['coach-scout','#b7560b'],['baseline','#657993']];
   return `<div class="cr-legend">${lines.map(([id,c])=>`<span style="--series:${c}">${name(id)}</span>`).join('')}</div>
     <svg viewBox="0 0 584 250" class="cr-plot" role="img" aria-label="每 16 局的胜率变化，竖线后对手改变打法。下方可查看数据。">
     <rect x="${edge}" y="17" width="${568-edge}" height="195" fill="#eff5ff"/>
     ${[0,25,50,75,100].map(v=>`<path d="M48 ${y(v)} H568" stroke="#d6dfec" ${v===50?'stroke-dasharray="4 3"':''}/><text x="41" y="${y(v)+5}" text-anchor="end">${v}%</text>`).join('')}
     <path d="M${edge} 17 V212" stroke="#536a8b" stroke-dasharray="4 4"/><text x="${edge+7}" y="${mask?84:38}">第 ${turn*16+1} 局换招</text>
     ${lines.map(([id,c],i)=>{
       const v=d.rows[id][scene];
       return `<polyline stroke="${c}" stroke-width="${i===2?2:3}" ${i===2?'stroke-dasharray="6 4"':''} fill="none" points="${v.map(([m],j)=>x(j)+','+y(m)).join(' ')}"/>${v.map(([m],j)=>`<g fill="${c}"><title>${name(id)} · 第 ${16*j+1}–${16*j+16} 局 · ${pct(m)}</title>${i===1?`<rect x="${x(j)-4}" y="${y(m)-4}" width="8" height="8"/>`:`<circle cx="${x(j)}" cy="${y(m)}" r="4"/>`}</g>`).join('')}`;
     }).join('')}
     ${Array.from({length:8},(_,i)=>`<text x="${x(i)}" y="234" text-anchor="middle">${16*i+1}–${16*i+16}</text>`).join('')}</svg>
     <p>${mask?'开头按概率叫，后来只叫 4 个 1。识招能继续换打法，研判已经锁定。':`第 65 局，赤狐换成按概率打的灰狼。识招刚换对手时只赢 ${pct(d.rows['coach-read'].shift[4][0])}，最后 16 局回升到 ${pct(d.rows['coach-read'].shift[7][0])}。`}</p>
     <details><summary>查看每段胜率和一代记录</summary><div class="cr-scroll"><table><thead><tr><th>局数</th>${lines.map(([id])=>`<th>${name(id)}</th>`).join('')}</tr></thead>
      <tbody>${Array.from({length:8},(_,i)=>`<tr><th>${i*16+1}–${i*16+16}</th>${lines.map(([id])=>`<td>${pct(d.rows[id][scene][i][0])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <p>每段合计 32 场 × 16 局。第一代识招还做过一次计时，第 65 局对手换成灰狼后，连续三局采用应对概率型对手的打法就算跟上。${32-d.first.response['coach-read'].missed} 场达到，中位用时 ${d.first.response['coach-read'].median} 局。二代可选打法增加，图中展示二代实测胜率，不沿用旧版计时。</p></details>`;
 }
 function hand(d){
   const s=d.sample['coach-read'],games=[['一代',d.first.sample['coach-read']],['二代',s]];
   return `<h2>同一手骰子，两代识招怎么打？</h2><p>第一场的第一局，赤狐先叫。两代教练拿到一样的骰子。</p>
     <div class="cr-hands">${[s.seat,1-s.seat].map(seat=>`<span>${seat===s.seat?'教练':'赤狐'}${[...s.hands[seat]].map(v=>`<b>${v}</b>`).join('')}</span>`).join('')}</div>
     ${games.map(([version,row])=>{
        return `<div class="cr-strip"><b>${version}${row.win?'赢':'输'}了</b><div>${row.actions.map((a,i)=>`<span class="${i%2===row.seat?'cr-mine':''}">${i%2===row.seat?'识招':'赤狐'}${CoachEngine.text(a)}</span>`).join('')}</div></div>`;
     }).join('')}
     <p>没人叫过 1，所以 1 也算 6。两边合起来有 ${s.count} 个 6。一代质疑「6 个 6」输了，二代加到「7 个 6」刚好够。这一局只用来解释动作。</p>`;
 }
 function independent(d){
    const h=d.holdout,r=h.rows,point=k=>r[k].all.pct[0],labels={baseline:'原五位陪练',v1:'第一代教练',v2:'二代四位教练','v2-read':'识招','v2-scout':'研判'};
    const title=k=>labels[k]||name(k),groups=['baseline','v1','v2'];
    const [v,lo,hi]=r.v2.all.vs_baseline_pp,[better,left,right]=r.v2.all.vs_v1_pp;
    const lines=groups.map(k=>`<div><span>${title(k)}</span><i><i style="width:${point(k)}%"></i></i><b>${pct(point(k))}</b></div>`).join('');
    const keys=['v2','v1','baseline','v2-scout','v2-read','coach-guard','coach-net',...old];
    return `<section class="cr-pane cr-hold">
      <div class="cr-heading"><h2>第一次遇到新对手，谁更强？</h2><small>五种新打法 · ${h.trials.toLocaleString('zh-CN')} 局</small></div>
      <div class="cr-grid"><div class="cr-bars">${lines}</div>
        <div><b>四位教练平均提高 ${fmt(v)} 个百分点</b>
        <p>练完再换五位对手，从第一局算起。四位教练中，研判以 <b>${pct(point('v2-scout'))}</b> 领先。全场最高的是原陪练「很少开骰」，赢了 <b>${pct(point('trust'))}</b>。</p><button class="cr-dl" data-cr-trust>用我的打法挑战「很少开骰」 →</button></div></div>
      <details><summary>对手怎么打？查看每位教练的成绩</summary>
       <div class="cr-scroll" tabindex="0" aria-label="新对手胜率，可横向查看"><table><thead><tr>${['角色','平均','叫 1','随机叫','逐步加叫','猜手牌','藏点'].map(l=>`<th>${l}</th>`).join('')}</tr></thead>
       <tbody>${keys.map(k=>`<tr class="${k==='v2'?'cr-new':''}"><th scope="row">${title(k)}</th>${['all',...h.opponents].map(s=>`<td>${pct(r[k][s].pct[0])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
       <p>五位对手分别偏好叫 1 取消万能、按概率抽取行动、选择最小可接受的叫法、根据叫法推测手牌、偶尔改叫第二顺位的点数。遇到随机出招的对手，四位教练平均比原陪练少赢 ${fmt(-r.v2.lot.vs_baseline_pp[0])} 个百分点。</p>
       <p>先固定程序，再测试。每位参赛者对每个对手打 32 场，每场 128 局，全程计分。守衡和锐锋在两代间共用成绩。新版比原陪练高 ${fmt(v)} 个百分点，配对 95% 区间为 ${fmt(lo)} 至 ${fmt(hi)}。比第一代高 ${fmt(better)} 个百分点，区间为 ${fmt(left)} 至 ${fmt(right)}。区间只反映这五种模拟对手下的随机波动。</p>
      </details>
    </section>`;
 }
 function render({app,icon,challenge}){
   const d=window.CoachScores;
   if(!d?.holdout||!ids.every(role)){
     app.innerHTML='<div class="research-banner"><h1>教练训练成绩尚未载入</h1><a href="#play">回对战桌</a></div>';
     return;
   }
   const info=window.CoachRun,r=d.validation;
   app.innerHTML=`<div class="cr">
     <div class="research-banner"><div><h1>挑一位教练，练一手</h1><p>双人简版 · 轮到你时点「看理由」，教练会用你的骰子示范。最后由你决定怎么叫。</p></div>
       <div class="bm-tools"><a href="#benchmark">大师体检 ${icon('arrow',16)}</a><a href="#arena">用我的打法试 100 局 ${icon('arrow',16)}</a></div></div>
     ${PeakReport.render(icon)}<div class="cr-cards">${ids.map((id,i)=>card(id,i,icon)).join('')}</div>
     ${independent(d)}
     <section class="cr-pane">
       <div class="cr-heading"><h2>练过的场景，教练表现如何？</h2><div class="cr-tabs">${[['all','实战赛 · 全程'],['locked','研究赛 · 锁定后']].map(([id,l],i)=>`<button data-phase="${id}" aria-pressed="${i===0}">${l}</button>`).join('')}</div></div>
       <div data-cr-scores aria-live="polite">${panel(d,'all')}</div>
     </section>
     <div class="cr-side">
       <section class="cr-pane">
         <div class="cr-heading"><h2>对手换招，谁能跟上？</h2><div class="cr-tabs"><button data-scene="shift" aria-pressed="true">中途换招</button><button data-scene="mask" aria-pressed="false">先装后骗</button></div></div>
         <div data-cr-plot>${trend(d,'shift')}</div>
       </section>
       <section class="cr-pane">${hand(d)}</section>
     </div>
     <section class="cr-pane cr-notes"><h2>哪些地方还会输？</h2>
      <p>锐锋在 ${info.hw} 上练了 ${info.episodes.toLocaleString('zh-CN')} 局。在另一组测试里，对手只叫 4 个 1 时，它赢了 <b>${pct(r.stress*100)}</b>。换成训练时没用过的四位旧模型，平均只赢 <b>${pct(r.other*100)}</b>，低于同场赤狐 17 的 ${pct(r.old*100)}。这两组分开报告，不计入上面的五组平均。</p>
      <p>第一次追加三个新对手时，教练平均只赢了 <b>${pct(d.release.round1_retest)}</b>，低于原陪练的 ${pct(d.retest.baseline.all.pct[0])}。补练后相同题目升到 ${pct(d.release.round2_retest)}。其中，对手一开始就叫很高时，四位平均仍比原陪练低 ${fmt(-d.retest.new.pressure.vs_baseline_pp[0])} 个百分点。</p>
      <details><summary>训练方法、局数和数据下载</summary>
       <p>识招和研判从一代的 9 套打法增加到 30 套，只用对方每局公开的第一步更新判断。没把握时可以借用守衡的打法。守衡从反复自我对弈中学习，让自己不容易被猜中。锐锋用神经网络和不同陪练、自身及过去的版本对战，训练结束后固定参数。</p>
       <p>当前五组成绩涵盖 ${d.trials.toLocaleString('zh-CN')} 局，每位 45,056 局。两位教练升级后重打相同的牌，其余七位沿用原成绩。另一次锐锋评测每位对手 10,000 局。这里展示预先固定的赛制与已完成的小规模实验。正式赛季另行计分。</p>
       <p>所有比赛只用模拟对手。面对五种新打法，四位教练的平均胜率是旧组的 ${fmt(d.holdout.rows.v2.all.pct[0]/d.holdout.rows.baseline.all.pct[0])} 倍。哪怕每局都赢，这项指标最多也只有 ${fmt(100/d.holdout.rows.baseline.all.pct[0])} 倍。</p>
       <button class="cr-dl" data-cr-download>下载成绩与区间数据</button>
      </details></section></div>`;
   const el=app.firstElementChild;
   el.onclick=e=>{
     const b=e.target.closest('button');if(!b)return;
     if(b.dataset.ctChallenge)return challenge(b.dataset.ctChallenge);
     if(b.matches('[data-pk-dl]'))return PeakReport.download();
     if(b.hasAttribute('data-cr-trust'))return Practice.previewOpponent('trust');
     if(b.hasAttribute('data-cr-download')){
       const link=document.createElement('a');
       link.href=URL.createObjectURL(new Blob([JSON.stringify({run:info,...d},null,2)],{type:'application/json'}));
       link.download='DiceLab-教练训练成绩.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),3000);return;
     }
     if(b.dataset.phase||b.dataset.scene){
       for(const a of b.parentElement.children)a.setAttribute('aria-pressed',String(a===b));
       if(b.dataset.phase)el.querySelector('[data-cr-scores]').innerHTML=panel(d,b.dataset.phase);
       if(b.dataset.scene)el.querySelector('[data-cr-plot]').innerHTML=trend(d,b.dataset.scene);
     }
   };
 }
 return {render};
})();
