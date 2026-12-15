/* Frozen experiment archive. Keep the browser experiment independent. */
(()=>{
  'use strict';
  const A=window.Archive, fmt=x=>x.toLocaleString('zh-CN'), pct=(x,n=2)=>(100*x).toFixed(n)+'%', pp=x=>(x>0?'+':'')+(100*x).toFixed(2);
  const kinds=['对战矩阵','叫骰记录对比','规则迁移','多人试跑','针对性回应'], sources=['原评测','独立补测'];
  const rivals=['概率型 · 50%','信任型 · 23%','怀疑型 · 69%','随机叫骰','不看手牌','补测 · 15%','补测 · 69%'];
  const labels=['概率型<br>50%','信任型<br>23%','怀疑型<br>69%','随机<br>叫骰','不看<br>手牌','补测<br>15%','补测<br>69%'];
  const keys=['always','cancel','none'], modes=['始终万能','叫 1 取消','从不万能'];
  let probeIdx=0,mode=0,opp=rivals[0],subset=1,trans=0,players=6,order='',direction=-1,ctx;
  const tabs=(items,active,key)=>`<div class="ra-tabs">${items.map((text,i)=>`<button data-${key}="${i}" aria-pressed="${active===i}">${text}</button>`).join('')}</div>`;
  const note=(a,b)=>`<div class="ev-note"><strong>${a}</strong><p>${b}</p></div>`;
  const color=v=>{
    const t=Math.min(1,Math.abs(v-.5)/.22)**.76;
    const rgb=(v<.5?[177,72,21]:[29,79,197]).map((c,i)=>Math.round([244,247,251][i]*(1-t)+c*t));
    return `--heat:rgb(${rgb.join(',')});color:${t>.68?'white':v<.5?'#6b2c0c':'#15315e'}`;
  };
  const legend='<span class="ev-legend">≤ 28%<i></i>50%<i></i>≥ 72%</span>';
  function matrix(){
    const {lab,icon,testId}=ctx;
    const rows=['full','two','last'].flatMap(k=>lab.models.filter(m=>m.history===k&&m.episodes===3072000));
    const fig=rows.map((m,i)=>`<div class="ev-row ${i&&i%3===0?'ev-sp':''}">
      <button data-cmd="focus-model" data-evmodel="${m.id}" aria-pressed="${testId===m.id}">${m.label.split(' · ')[0]}<span>${m.seed}</span></button>
      ${rivals.map((name,j)=>{
        const r=lab.matches.find(x=>x.model===m.id&&x.opponent===name);
        return `<button data-evcell="${j}" data-mid="${m.id}" aria-pressed="${m.id===testId&&name===opp}" title="${m.label} 对 ${name}　${pct(r.win)}　95% 区间 ${pct(r.lo)} – ${pct(r.hi)}" style="${color(r.win)}">${pct(r.win,1).slice(0,-1)}</button>`;
      }).join('')}</div>`).join('');
    return `<div class="ev-split">
      <section class="ra-surface ev-grid">
        <div class="ra-title"><h2>模型对战胜率 <small>单位 %</small></h2>${legend}</div>
        <div class="matrix" role="group" aria-label="九组模型与七项基准，选择格子查看测量详情">
          <div class="ev-row ev-col"><span>可见叫骰<b>种子</b></span>${labels.map(s=>'<span>'+s+'</span>').join('')}</div>${fig}
        </div>
        <div class="ev-foot">${icon('help',16)}<span>双人简版中，23% 与 50% 的开骰决定完全相同。补测改用 15%，并重新抽牌。</span></div>
      </section><aside class="ra-surface ev-side"></aside></div>
      <section class="ra-surface ev-rows"></section>`;
  }
  const splitBar=(name,x)=>`<div class="ev-bar"><span>${name}</span><i><b style="width:${pct(x)}"></b></i><strong>${pct(x)}</strong></div>`;
  function focus(id,op){
    const {app,lab,icon,modelName,set}=ctx;
    set(id);ctx.testId=id;
    const rows=lab.matches.filter(x=>x.model===id);
    const m=rows.find(x=>x.opponent===op)||rows[0];
    opp=m.opponent;
    app.querySelectorAll('[data-evcell]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mid===id&&rivals[b.dataset.evcell]===opp));
    app.querySelectorAll('[data-evmodel]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.evmodel===id));
    app.querySelector('.ev-side').innerHTML=`<div class="ra-title"><h2>单组详情</h2>
      <label class="ra-filter"><select id="test-model" aria-label="查看模型">${lab.models.filter(m=>lab.matches.some(t=>t.model===m.id)).map(r=>`<option value="${r.id}" ${id===r.id?'selected':''}>${modelName(r.id)}</option>`).join('')}</select>${icon('down',14)}</label></div>
      <div class="ev-stat" aria-live="polite"><span>对阵　<strong>${opp}</strong></span><b>${pct(m.win)}</b>
      <div class="ev-ci">95% 置信区间　${pct(m.lo)} – ${pct(m.hi)}</div></div>
      <div class="ev-seats">${splitBar('先手',m.first)}${splitBar('后手',m.second)}
      <div class="ev-axis"><span>0</span><span>50%</span><span>100%</span></div></div>
      <div class="ev-duo"><div>参赛局数<b>${fmt(m.games)}</b></div><div>平均行动数<b>${m.turns.toFixed(2)}</b></div></div>
      <button type="button" class="nm-sample-link" data-cmd="try-sample" data-arg="${id}">${icon('lens',17)}用这个模型看下一步${icon('next',16)}</button>
      <div class="ev-links"><button class="ra-link" data-cmd="model-example" data-arg="${id}">出招示例</button><button class="ra-link" data-dive="lens">${icon('lens',17)}开局偏好</button><button class="ra-link" data-dive="train">${icon('train',17)}看训练曲线</button><button class="ra-link" data-dive="play">${icon('play',17)}挑战它</button></div>`;
    const fields=[['opponent','对手'],['win','胜率'],['lo','95% 下界'],['hi','95% 上界'],['first','先手'],['second','后手'],['turns','平均行动数'],['games','局数']];
    if(order)rows.sort((a,b)=>direction*(typeof a[order]==='string'?a[order].localeCompare(b[order],'zh-CN'):a[order]-b[order]));
    app.querySelector('.ev-rows').innerHTML=`<div class="ra-title"><h2>${modelName(id)} <small>全部 ${rows.length} 项评测</small></h2><button class="ra-link" data-eout="rows">${icon('download',16)}导出本模型</button></div>
      <div class="ev-table"><table><thead><tr>${fields.map(([key,l])=>`<th><button data-sort="${key}">${l} ${order===key?direction>0?'↑':'↓':'↕'}</button></th>`).join('')}</tr></thead>
      <tbody>${rows.map(r=>`<tr class="${opp===r.opponent?'picked':''}"><th><button data-vs="${r.opponent}">${r.opponent}</button></th>${fields.slice(1).map(([k])=>`<td>${k==='games'?fmt(r[k]):k==='turns'?r[k].toFixed(2):pct(r[k])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <p class="lab-hint">每副牌互换座位各打一盘，区间按牌局对估算。平均行动数含最后一次开骰。训练种子之间的波动另见叫骰记录对比。</p>`;
  }
  function differences(){
    const src=subset?A.distinct:A.primary;
    const sets=['last','two'].map(k=>src.comparisons[subset?k:'full_vs_'+k]);
    const data=sets.map(s=>[...s.per_seed.map(x=>x.difference||x),s.mean||s.mean_difference]);
    const unit=Math.ceil(Math.max(...data.flat(2).map(Math.abs))*100/3)*3;
    const x=v=>50+50*v*100/unit;
    return `<section class="ra-surface ev-study"><div class="ra-title"><h2>保留更早的叫骰记录，胜率会提高吗？</h2>${tabs(sources,subset,'subgroup')}</div>
      <p class="lab-hint">用看本局全部叫骰的模型胜率减去只看最近 1 次或 2 次叫骰的模型胜率，单位为百分点。每个训练种子分别对阵 ${subset?'15%':'23%'} 和 69% 两个门槛，等权平均。每项 ${fmt(src.pairs)} 对牌。</p>
      <div class="ev-forests">${data.map((set,i)=>`<div><h3>本局全部叫骰 − 最近 ${i?2:1} 次叫骰</h3>
      <div class="ev-forest key"><span>种子</span><div>${[-1,-.5,0,.5,1].map(t=>`<span>${(unit*t)}</span>`).join('')}</div><span>差值 [95% 区间]</span></div>
      ${set.map(([v,l,h],j)=>`<div class="ev-forest ${j===3?'avg':''}"><span>${src.seeds[j]||'均值'}</span><div>
       <i style="left:${x(l)}%;width:${x(h)-x(l)}%"></i><b style="left:${x(v)}%"></b></div><span>${pp(v)} <small>[${pp(l)}, ${pp(h)}]</small></span></div>`).join('')}
       </div>`).join('')}</div>
       ${note('多看几次叫骰带来的胜率变化因训练种子而异','看本局全部叫骰与只看最近 1 次叫骰相比，平均胜率差为 '+pp(data[0][3][0])+' 个百分点。与只看最近 2 次叫骰相比，平均胜率差为 '+pp(data[1][3][0])+' 个百分点。横线只描述固定模型在配对牌局上的抽样误差。仅有三个训练种子，不能据此断言新训练也会受益。')}
       <p class="lab-hint">评测种子 ${src.test_seed} · ${subset?'补测用不同门槛和新牌检验结果能否延续。':'原评测的 23% 与训练参照 50% 在此规则下等价。'} 正值表示看本局全部叫骰的模型胜率较高。</p></section>`;
  }
  function transfer(){
    const rows=A.transfer.rows.filter(x=>x.rival===['prob','patient','skeptic'][trans]);
    return `<section class="ra-surface ev-study"><div class="ra-title"><h2>换一条万能骰规则，原模型还能赢吗？</h2>${tabs(['概率型 50%','信任型 15%','怀疑型 69%'],trans,'rival')}</div>
     <p class="lab-hint">横向读同一个模型换规则后的胜率，纵向读同一条规则下不同模型的表现。每格 ${fmt(A.transfer.n)} 对牌，括号内为 95% 区间。</p>
     <div class="ev-transfer"><b>训练 ↓<br>评测 →</b>${modes.map(t=>'<b>'+t+'</b>').join('')}
     ${keys.map((key,i)=>`<b>${modes[i]}</b>${keys.map(k=>{
       const r=rows.find(t=>t.train===key&&t.mode===k),[v,l,h]=r.win;
       return `<div class="${key===k?'same':''}" style="${color(v)}"><strong>${pct(v)}</strong><span>[${pct(l,1)}, ${pct(h,1)}]</span><small>先 ${pct(r.first,1)}　后 ${pct(r.second,1)}</small></div>`;
     }).join('')}`).join('')}</div><div class="ra-title"><span class="lab-hint">描边标记训练与评测规则相同的格子</span>${legend}</div>
     ${note('这组训练只跑了种子 17','三个能看到本局全部叫骰的模型在 T4 上分别训练，随后在 CPU 上冻结权重评测。评测使用同一批牌，种子 '+A.transfer.seed+'。规则改变会同时影响对手行为，单格差异无法单独归因于神经网络。')}</section>`;
  }
  function crowd(){
    const r=A.crowd.rows.find(t=>t.players===players);
    return `<section class="ra-surface ev-study"><div class="ra-title"><h2>多人桌上，谁更常卷入开骰？</h2>${tabs([3,4,5,6].map(n=>n+' 人'),players-3,'crowd')}</div>
      <p class="lab-hint">${players} 人 · ${r.min_bid} 个起叫 · ${fmt(A.crowd.base_tables)} 副牌 × ${players} 次轮换，共 ${fmt(r.games)} 局。策略按门槛编号，每个策略轮流先叫。</p>
      <div class="ev-bots"><div><b>策略 / 门槛</b><b>局均净得分</b><b>参与结算率</b></div>${r.net.map((v,i)=>`<div><b>${String.fromCharCode(65+i)}　${pct(r.thresholds[i],0)}</b>
       <div><i class="net"><em style="left:${50+Math.min(v,0)*50}%;width:${50*Math.abs(v)}%;background:${v<0?'#c86b34':'#2d62c8'}"></em></i>${v>0?'+':''}${v.toFixed(3)}</div>
       <div><i><em style="width:${pct(r.involved[i])}"></em></i>${pct(r.involved[i],1)}</div></div>`).join('')}<div><span></span><span>−1　/　0　/　+1</span><span>0 至 100%</span></div></div>
       ${note('固定概率策略试跑','只有叫骰方和开骰方计入结算，赢家 +1，输家 −1，其他人 0。参与率相加为 200%。重复门槛代表不同玩家，邻座组合也会影响结果。')}
       <p class="lab-hint">数据种子 ${A.crowd.seed} · 尚未训练多人神经网络。试跑的门槛组合与互动桌不同。轮换之间共享骰面，本页只报告描述统计。</p></section>`;
  }
  function response(){
    const {modelName,icon}=ctx;
    const records=Object.entries(A.responses).sort((a,b)=>b[1].mean_win-a[1].mean_win);
    const data=records.map(([id,r])=>`<div class="ev-res" data-res="${id}">
      <span>${modelName(id)}</span><div><i><b style="width:${pct(r.mean_win)}"></b></i><b>${pct(r.mean_win)}</b></div>
      <span>${pct(r.responder_first)}</span><span>${pct(r.responder_second)}</span>
      <span>${pct((r.mc_win[0]+r.mc_win[1])/2)}</span><span>${r.exploitability_lower_bound.toFixed(4)}</span>
      <button class="ra-link" data-repeat="${id}">复测 ${icon('next',14)}</button></div>`).join('');
    return `<section class="ra-surface ev-study"><div class="ra-title"><h2>对手知道模型的打法后，能赢多少？</h2></div>
      <p class="lab-hint">以下胜率都从针对性对手的视角计算。它事先研究过冻结模型，看不到对方手牌。每局只允许自己叫一次，再轮到自己就必须开。</p>
      <div class="ev-table"><div class="ev-res key"><span>被研究的模型</span><span>对手平均胜率</span><span>对手先手</span><span>对手后手</span><span>模拟复核</span><span>可利用度下界</span><span>本机</span></div>${data}</div>
      ${note('对手平均胜率与可利用度是两个量','先后手分别枚举全部 252 种手牌，加权求受限打法中的最佳回应。平均胜率等于先后手胜率的均值，条形中线为 50%。可利用度下界等于两个胜率之和减 1，单位为每局净得分。解除叫骰次数限制后，对手还有可能做得更好。')}
      <p class="lab-hint">模拟复核每个座位各 20,000 局。点「复测」可在本机重跑，表单结果按被研究模型的胜率展示，方向与上表相反。</p></section>`;
  }
  function intervention(){
    const r=A.probe,types={patient:'信任型 15%',skeptic:'怀疑型 69%',prob:'概率型 50%',self:'原模型',blind:'不看手牌'};
    const interval=([v,l,h])=>`<td><b>${pp(v)}</b> [${pp(l)}, ${pp(h)}]</td>`;
    return `<section class="ra-surface ev-intervention" style="margin-top:18px"><div class="ra-title"><h2>同一模型，临时遮住部分记录</h2>${tabs([17,29,43].map(s=>'种子 '+s),probeIdx,'probe')}</div>
      <p class="lab-hint">上图比较分别训练的模型。这里固定能看到本局全部叫骰的模型权重，只在推理时截短输入，观察该模型怎样使用更早的信息。两列差值单位为百分点，方括号内为配对 95% 区间。</p>
      <div class="ev-table"><table><thead><tr><th>对手</th><th>本局全部叫骰</th><th>最近 2 次叫骰</th><th>最近 1 次叫骰</th><th>全部 − 最近 2 次</th><th>全部 − 最近 1 次</th></tr></thead>
      <tbody>${r.rows.filter(x=>x.seed===[17,29,43][probeIdx]).map(t=>`<tr><th>${types[t.opponent]}</th>${['full','two','last'].map(k=>`<td>${pct(t.scores[k])}</td>`).join('')}${interval(t.full_minus_two)}${interval(t.full_minus_last)}</tr>`).join('')}</tbody></table></div>
      <div class="ra-title"><p class="lab-hint">探索性干预 · 每组 ${fmt(r.pairs)} 对牌 · 评测种子 ${r.test_seed} · 输入变化也可能偏离训练时的分布。</p>
      <button class="ra-link" data-eout="probe">${ctx.icon('download',16)}导出干预与开局记录</button></div></section>`;
  }
  function archiveNotes(lab){
    return `<details class="ra-surface ev-notes"><summary>实验笔记与局限</summary>${lab.notes.map(n=>`<article><strong>${n.title}</strong><p>${n.body}</p></article>`).join('')}
      <p class="lab-hint">冒险叫法的记录来自已有自战样本，同一局可贡献多条记录。各实验的样本、对手和统计目标不同，请分开解读。</p></details>`;
  }
  function draw(){
    const {app,testId}=ctx;
    app.querySelector('.ev-tabs').innerHTML=tabs(kinds,mode,'study');
    app.querySelector('.ev-main').innerHTML=[matrix,differences,transfer,crowd,response][mode]()+(mode===1?intervention():'');
    if(!mode)focus(testId,opp);
  }
  function render(c){
    ctx=c;
    const {app,lab,icon,testId,download}=c;
    app.innerHTML=`<div class="evaluation"><div class="research-banner"><div><h1>实验结果</h1><p>双人评测 · 矩阵 63 组 · 含模型互测和中间检查点共 ${lab.matches.length} 组，每组 10,000 对牌</p></div>
      <div class="ra-tools"><button class="ra-button" data-eout="study">${icon('download',17)}导出当前数据</button><button class="ra-button solid" data-make>${icon('plus',17)}新建对战实验</button></div></div>
      <div class="ev-tabs"></div><div class="ev-main"></div><div id="sandbox"></div>${archiveNotes(lab)}</div>`;
    draw();
    const box=app.querySelector('#sandbox');
    DiceCompare.mount(box,testId,download);
    const el=app.querySelector('.evaluation');
    el.onchange=e=>{if(e.target.id==='test-model'){focus(e.target.value,opp);el.querySelector('#test-model').focus({preventScroll:true});}};
    el.onclick=e=>{
      const btn=e.target.closest('button');if(!btn)return;
      const d=btn.dataset;
      if('study'in d){mode=+d.study;draw();}
      if('subgroup'in d){subset=+d.subgroup;draw();}
      if('rival'in d){trans=+d.rival;draw();}
      if('probe'in d){probeIdx=+d.probe;draw();}
      if('crowd'in d){players=3+Number(d.crowd);draw();}
      if('evcell'in d||'evmodel'in d){
        focus(d.evmodel||d.mid,rivals[d.evcell]||opp);
        if(innerWidth<=950)app.querySelector('.ev-side').scrollIntoView({block:'nearest'});
      }
      if(d.sort){direction=order===d.sort?-direction:-1;order=d.sort;focus(c.testId,opp);}
      if(d.vs){focus(c.testId,d.vs);app.querySelector('.ev-side').scrollIntoView({block:'nearest'});}
      if(d.eout==='rows')download(c.testId+'-matches',lab.matches.filter(r=>r.model===c.testId));
      if(d.eout==='study')download(['matches','history','transfer','crowd','responses'][mode],[lab.matches,subset?A.distinct:A.primary,A.transfer,A.crowd,A.responses][mode]);
      if(d.dive==='play')c.faceModel(c.testId);
      if(d.dive==='lens')c.inspectHand({model:c.testId,tab:'style'});
      if(d.dive==='train')c.openTrain(c.testId.split('-s')[0]);
      if(d.eout==='probe')download('history-probe',A.probe);
      if('make'in d||d.repeat){
        const sel=box.querySelector('select[name=a]');
        if(!sel.disabled){sel.value=d.repeat||c.testId;
          if(d.repeat)box.querySelector('select[name=b]').value='response';
          sel.dispatchEvent(new Event('change',{bubbles:true}));}
        box.querySelector('details').open=true;box.scrollIntoView({block:'center'});sel.focus({preventScroll:true});
      }
    };
  }
  function guide(){
    return '<div class="rules"><h3>模型能看到什么</h3><p>自己的五颗骰子、先后手、万能状态和公开叫骰。主实验的三组模型分别能看到本局全部叫骰、最近 2 次叫骰或最近 1 次叫骰。自己和对手的叫骰都算，每局重新计数，每组用 17、29、43 三个种子训练。均取第 3,000 步终点。</p><h3>三个概率的区别</h3><p>回放的动作概率来自模型。直接开骰的胜率按当前信息推断。实验胜率则按大量完整对局统计。一次选择的概率高，不能保证这次会赢。</p><h3>如何比较</h3><p>双人评测每副牌交换座位。区间用牌局对的样本均值 ± 1.96 倍标准误估计，对比叫骰记录时先在同一副牌上做差。区间不包含重新训练造成的波动。</p><h3>实验边界</h3><p>主实验使用叫 1 后取消万能的规则。规则迁移和多人试跑采用单独的实验设计。浏览器临时实验保留在当前会话，不写入归档。</p></div>';
  }
  window.EvaluationView={render,guide};
})();
