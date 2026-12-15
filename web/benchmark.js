// Public development batteries. Published runs and local rerolls never share data.
window.BenchmarkView=(()=>{
 'use strict';
 const S=BenchScores,B=BenchEngine;
 const groups={
   A:['接近上限','熟悉对手后，还差多少？','第 33–64 局','三位陪练始终按固定规则打。两版大师自行判断对手，最优打法提前知道规则。'],
   B:['陌生打法','第一次见的新打法，能赢吗？','全部 64 局','三种新打法没有参与本轮大师训练。现在题目已经公开，下次只能用于开发复测。'],
   C:['认招速度','刚碰面，试错要付出多少？','前 8 局','随机安排三种开骰习惯，一场只用一种。大师没收到对手身份，从第一局就开始计分。'],
   D:['中途换招','对手突然换招，跟得上吗？','换招后 8 局','第 33 局起改变习惯。看第 33–40 局的表现，再看最后八局有没有恢复。'],
   E:['识破伪装','对手故意骗它，会中招吗？','第 21–40 局','前 20 局让大师形成印象，中间 20 局反过来利用它的判断，第 41 局起换回原打法。'],
   F:['双方学习','对手也在学习，谁占上风？','全部 64 局','双方都能跨局调整。两版大师面对的起始条件一样，之后各自影响对手的打法。']
 };
 const num=x=>x.toLocaleString('zh-CN'),fix=x=>Math.abs(x)<.005?'0.00':x.toFixed(2),pct=x=>fix(x)+'%';
 const delta=x=>(x>=.005?'+':'')+fix(x),pp=x=>Math.abs(x)<.005?'基本持平':(x<0?'低 ':'高 ')+fix(Math.abs(x))+' 个百分点';
 const bid=a=>a?'叫 '+Math.ceil(a/6)+' 个 '+((a-1)%6+1):'开骰';
 const side={current:'新大师',old:'旧大师',oracle:'最优打法'};
 const colors={current:'#205ec8',old:'#ba5919',oracle:'#077c73'};
 const tag=(v,i)=>'<span class="bm-id">'+v+'</span>';
 const methods=()=>`<div class="rules"><h3>怎么比较两版大师？</h3>
   <p>双人简版。新大师是应变，旧大师是研判。两版拿到相同的骰子，先后手轮换。每个对手各测 256 场，每场 64 局，开场都清空双方记忆。六组各考一种能力，分开计分。</p>
   <p>只有接近上限、认招速度两组有最优打法。它提前知道对手的固定规则，仍看不到对手的骰子。用同一批骰子算两种打法差了多少，单次实测可能比长期理论值高或低。</p>
   <p>差值区间按整场配对估计。若区间跨过零，这批结果还分不清哪版更强。公开题都可以反复试，保留检查只展示汇总。陌生打法和中途换招两组之间有 34 局使用了相同的发牌种子。组内没有重复，六组分别看。</p></div>`;
 function render({app,icon,die,download,challenge}){
   let key='A',selected='',mode='windows',size=4096,at=8,trial=null,position=0,fresh=false;
   const view=document.createElement('div');view.className='bm';app.replaceChildren(view);
   const q=s=>view.querySelector(s);
   const data=()=>S.entries[selected]||S.groups[key];
   const active=()=>selected||S.groups[key].ids[0];
   const rival=()=>B.find(active());
   const sealed=S.sealed;
   const title=()=>`<div class="research-banner"><div><h1>大师体检</h1>
     <p>两版大师对阵 18 位公开陪练。选一项看成绩，或自己下场试试。</p></div>
     <div class="bm-tools"><a href="#tests">${icon('prev',16)}实验结果</a><button data-bm="export">${icon('download',16)}下载成绩</button></div></div>`;
   function tabs(){
     return '<div class="bm-tabs" role="group" aria-label="六项能力">'+Object.keys(groups).map(k=>
       `<button data-group="${k}" aria-pressed="${key===k}">${tag(k)}${groups[k][0]}</button>`).join('')+'</div>';
   }
   const metric=(l,v,c='')=>`<div class="bm-stat ${c}"><span>${l}</span><strong>${v}</strong></div>`;
   function example(){
     const [prev,first,early,late]=S.diagnostic;
     const rating=d=>(100*d.wins/d.total).toFixed(1)+'%';
     return `<div class="bm-example"><div><strong>为什么第 21 局只赢了 ${rating(first)}？</strong><p>假灰狼前 20 局模仿灰狼，新大师赢了 ${rating(prev)}。第 21 局它突然反制，新大师只赢 ${first.wins} / ${first.total}。这是赛后挑出的例子。</p></div>
      <button data-bm="wolf">看这局怎么输的 ${icon('arrow',16)}</button></div>`;
   }
   function report(){
     const g=groups[key],d=data(),m=d.focus,ref='oracle' in m,subject=selected?d.name:'全组三位陪练';
     const [change,lo,hi]=ref?m.gap:m.delta;
     const other=ref?'同骰最优打法':'旧大师';
     const message=Math.abs(change)<.005?`新大师与${other}基本持平。`:`新大师比${other}${pp(ref?-change:change)}。`;
     const interval=`${ref?'最优打法减新大师':'新版减旧版'}的差值，约 95% 区间为 ${fix(lo)} 至 ${fix(hi)} 个百分点。${lo<=0&&hi>=0?'区间包含零。':''}`;
     return `<div class="bm-topline"><div><h2>${g[1]}</h2><p>${g[3]}</p></div>
       <span>${g[2]} · 每版 ${num(m.games)} 局</span></div>
       <div class="bm-split">
        <aside><div class="bm-side-title"><h3>选择陪练</h3><small>新大师胜率</small></div>
          <div class="bm-roster" role="group" aria-label="按陪练查看">
          ${['',...S.groups[key].ids].map(id=>{
            const p=id?S.entries[id]:S.groups[key];
            return `<button data-rival="${id}" aria-pressed="${selected===id}">
            ${id?`<span class="likeness guest-${BenchRoom.role(id)[0]}"></span>`:`<span class="bm-all">${icon('users',20)}</span>`}
            <span>${p.name||'全组平均'}</span><b>${pct(p.focus.current)}</b></button>`;
          }).join('')}</div>
          <div class="bm-rival"><p>${selected?rival().description:'点击名字，查看它的打法和单独成绩。'}</p>
            <button data-bm="play" class="bm-solid">和${rival().name}打一局 ${icon('arrow',16)}</button>
            <label class="bm-size">每版试赛<select aria-label="AI 试赛规模">${[[64,'试跑'],[1024,'探索'],[4096,'标准'],[16384,'深度']].map(([n,v])=>`<option value="${n}" ${n===size?'selected':''}>${v} · ${num(n)} 局</option>`).join('')}</select></label>
            <button data-bm="prompt" class="bm-prompt">用我的 AI 挑战${rival().name} ${icon('next',14)}</button></div>
        </aside>
        <div class="bm-plot"><div class="bm-stats">${metric('新大师 · 应变',pct(m.current),'bm-blue')}${metric('旧大师 · 研判',pct(m.old))}
         ${ref?metric('同骰最优打法',pct(m.oracle),'bm-green'):metric('胜率变化',delta(m.delta[0])+'<em> 个百分点</em>',m.delta[0]<0?'bm-down':'bm-green')}</div>
         <div class="bm-callout">${subject} · ${g[2]}，${message}</div>
         <div class="bm-plot-title"><h3>${mode==='loss'?'每场平均比最优打法少赢几局':'学习曲线'}</h3><div class="bm-modes">${[['windows','分段胜率'],['cumulative','累计胜率'],...(ref?[['loss','累计少赢']]:[])].map(([k,l])=>`<button data-mode="${k}" aria-pressed="${mode===k}">${l}</button>`).join('')}</div></div>
         <div class="bm-chart"></div>
         <div class="bm-readout" aria-live="polite"></div>
         <details class="bm-details"><summary>查看区间和计算方法</summary><p>${interval}</p>
         <p>${ref?'最优打法事先知道对手的固定规则，使用和大师相同的发牌，依靠自己的骰子和公开叫法做决定。'+(d.ceiling?`针对${d.name}的长期理论上限是 ${pct(d.ceiling)}，这批骰子的实测值会波动。`:'三位陪练分别使用各自的最优对策。'):'本组没有经过证明的最优解，只比较同场两版大师的表现。'}每位陪练各打 256 场。区间按场配对计算，反映发牌和出招的随机性。</p>
         <table><thead><tr><th>局号</th><th>新大师</th><th>旧大师</th>${ref?'<th>最优打法</th>':''}</tr></thead><tbody>${d.windows.map(w=>`<tr><th>${w.a}–${w.b}</th><td>${pct(w.current)}</td><td>${pct(w.old)}</td>${ref?`<td>${pct(w.oracle)}</td>`:''}</tr>`).join('')}</tbody></table></details>
        </div></div>`;
   }
   function seriesData(){
     const d=data(),loss=mode==='loss';
     // The archived cumulative rows only contain regret. Recover exact reference
     // win counts from the smaller disjoint windows before accumulating them.
     let wins=0,games=0;
     const items=mode==='windows'?d.windows:loss||!('oracle' in d.all)?d.cumulative:d.cumulative.map((v,i)=>{
       const w=d.windows[i];
       wins+=Math.round(w.games*w.oracle/100);games+=w.games;
       return {...v,oracle:100*wins/games};
     });
     const fields=loss?['loss','oldLoss']:['current','old',...('oracle' in d.all?['oracle']:[])];
     const keys=['current','old','oracle'];
     return {items,fields,keys,loss};
   }
   function drawChart(){
     const {items,fields,keys,loss}=seriesData(),el=q('.bm-chart');
     const W=Math.max(235,el.clientWidth),H=W<450?210:230,low=loss?Math.min(0,Math.floor(Math.min(...items.flatMap(d=>fields.map(f=>d[f]))))):0;
     const high=loss?Math.ceil(Math.max(...items.flatMap(d=>fields.map(f=>d[f])))/4)*4||4:100;
     const x=v=>36+(W-52)*(v-4)/60,y=v=>H-31-(H-51)*(v-low)/(high-low);
     const ticks=[0,1,2,3,4].map(i=>low+(high-low)*i/4);
     const mark=key==='D'?[32,40]:key==='E'?[20,40]:key==='A'?[32,64]:key==='C'?[4,8]:null;
     const band=mark?`<rect x="${x(mark[0])}" y="16" width="${x(mark[1])-x(mark[0])}" height="${H-47}" fill="#edf3ff"/>`:'';
     const values=items.map((d,i)=>d.b);
     const legends=fields.map((f,i)=>`<span style="--bm-col:${colors[keys[i]]}">${side[keys[i]]}</span>`).join('');
     el.innerHTML=`<div class="bm-legend">${legends}</div>
       <svg role="img" aria-label="${loss?'累计净少赢局数':'胜率'}随场内局号变化，点选图上各段可查看数值" viewBox="0 0 ${W} ${H}" width="100%" height="${H}">
       ${band}${ticks.map(t=>`<path d="M36 ${y(t)}H${W-16}" stroke="#dbe4f0" stroke-dasharray="3 4"/><text x="30" y="${y(t)+4}" text-anchor="end">${Number(t.toFixed(2))}${loss?'':'%'}</text>`).join('')}
       ${values.map((b,i)=>i===0&&W<500?'':`<text x="${x(b)}" y="${H-11}" text-anchor="middle">${b}</text>`).join('')}
       <path class="bm-marker" d="M${x(items[at].b)} 16V${H-31}" stroke="#8294b0" stroke-dasharray="4 3"/>
       ${fields.map((f,i)=>`<polyline points="${items.map(d=>x(d.b)+','+y(d[f])).join(' ')}" stroke="${colors[keys[i]]}" fill="none" stroke-linejoin="round" stroke-width="${i===0?3:2.2}" ${i===2?'stroke-dasharray="6 4"':''}/>${items.map((d,j)=>`<circle data-pt="${j}" cx="${x(d.b)}" cy="${y(d[f])}" r="${j===at?4.5:3}" fill="${colors[keys[i]]}" stroke="#fff" stroke-width="1.4"/>`).join('')}`).reverse().join('')}
       </svg>
       <div class="bm-targets">${items.map((d,i)=>{
         const left=i?(x(values[i-1])+x(d.b))/2:28,right=i+1<values.length?(x(d.b)+x(values[i+1]))/2:W;
         return `<button data-at="${i}" data-x="${x(d.b)}" style="left:${100*left/W}%;width:${100*(right-left)/W}%" aria-label="查看第 ${d.b} 局的数据"></button>`;
       }).join('')}</div>`;
     function select(i){
       at=i;
       q('.bm-marker').setAttribute('d','M'+q('[data-at="'+i+'"]').dataset.x+' 16V'+(H-31));
       el.querySelectorAll('circle').forEach(o=>o.setAttribute('r',+o.dataset.pt===i?'4.5':'3'));
       const d=items[at];
       q('.bm-readout').innerHTML=`<b>第 ${d.a||1}–${d.b} 局</b>${fields.map((f,j)=>`<span style="color:${colors[keys[j]]}">${side[keys[j]]} ${loss?fix(d[f])+' 局':pct(d[f])}</span>`).join('')}`;
     }
     el.querySelectorAll('button').forEach(o=>{o.onpointerenter=o.onfocus=o.onclick=()=>select(+o.dataset.at);});
     select(at);
   }
   function showReplay(){
     const name=rival().name,entry=S.entries[active()];
     const source=trial||B.series(active(),entry.exampleSeed);
     if(!trial&&source.bits.join('')!==entry.exampleBits)throw Error('这场重放的胜负与记录不一致。');
     trial=source;
     const rows=trial.rows,r=rows[position],n=rows.reduce((v,r)=>v+Number(r.current.win),0);
     const dice=(x)=>`<span class="bm-hand" aria-label="${x.join('、')}">${x.map(a=>die(a)).join('')}</span>`;
     function wolfLesson(){
       if(fresh||trial.id!=='e-wolf'||position!==20)return '';
       const h=r.current.h.slice(0,-1);
       const matches=PeakTables.hands.filter(k=>{
         const hand=Array.from(k,Number);
         return h.every((a,i)=>i%2===r.seat||DiceTable.choose(2,hand,h.slice(0,i),.5)===a);
       });
       if(matches.length!==1||r.current.policy!==30+PeakTables.reps.indexOf(.5)||
          PeakCoach.known(.5,r.hands[r.seat],h)!==r.current.h.at(-1))return '';
       const replies=h.filter((a,i)=>i%2!==r.seat).map(a=>bid(a).slice(2)).join('、');
       return `<div class="bm-callout bm-lesson"><strong>为什么敢叫 6 个 1？</strong> 前 20 局对手都按灰狼的规则打。如果这局仍是灰狼，能依次接出 ${replies} 的手牌只有 ${[...matches[0]].join('、')}。加上大师自己的两颗 1，刚好够六颗。可假灰狼这局换了打法，手里只有一颗 1。它一开骰，大师就输了。</div>`;
     }
     const path=(p,label)=>{
       const last=p.h.at(-1),need=Math.ceil(last/6),face=(last-1)%6+1;
       return `<div class="bm-path"><h4>${label} ${p.win?'赢':'输'}<small>${name} · ${p.approach}</small></h4>
       <ol>${[...p.h,0].map((a,j)=>`<li><span>${j%2===r.seat?label:name}</span><b>${bid(a)}</b></li>`).join('')}</ol>
       <p>一共 ${p.count} 个 ${face}，${p.count>=need?'够':'不够'} ${need} 个。${p.win?label:name}赢了。</p></div>`;
     };
     q('.bm-sample').innerHTML=`<div class="bm-replay-top"><div><h2>和${name}交手的一场</h2><p>${fresh?'本机新跑的 64 局，单独计分。':'复现公开记录的第一场。'}新大师赢 ${n} 局，旧大师赢 ${rows.filter(row=>row.old.win).length} 局。</p></div>
       <div class="bm-tools"><button data-bm="rerun">${icon('replay',16)}换骰再测 64 局</button><button data-bm="trace" aria-label="下载本场对局">${icon('download',16)}本场</button></div></div>
       <div class="bm-track-label"><span>选一局看双方怎么叫</span><span>蓝色为新大师赢，灰色为输</span></div>
       <div class="bm-track">${rows.map((v,i)=>`<button data-pos="${i}" class="${v.current.win?'won':''}" aria-label="第 ${i+1} 局，新大师${v.current.win?'赢':'输'}" aria-pressed="${i===position}"></button>`).join('')}</div>
       <div class="bm-steps"><button data-bm="prev" aria-label="上一局" ${!position?'disabled':''}>${icon('prev',16)}</button><strong>第 ${position+1} 局</strong><button data-bm="next" aria-label="下一局" ${position===63?'disabled':''}>${icon('next',16)}</button>
       <button data-bm="lost" ${n===64?'disabled':''}>看下一局失利</button></div>
       <div class="bm-dice"><span>大师${r.seat?'':'先叫'} ${dice(r.hands[r.seat])}</span><span>${name}${r.seat?'先叫':''} ${dice(r.hands[1-r.seat])}</span></div>
       ${wolfLesson()}<div class="bm-paths">${path(r.current,'新大师')}${path(r.oracle||r.old,r.oracle?'最优打法':'旧大师')}</div>
       <p class="bm-fine">这是赛后回放。两条路线拿到同一手骰子，只能看到自己的牌和公开叫法。${r.oracle?'最优打法按长期赢面选招，单局仍可能输。':'陪练根据实际应对分别行动，因此两边的后续叫法可能不同。'}</p>`;
   }
   function draw(){
     
     view.innerHTML=title()+tabs()+`<section class="bm-panel">${report()}</section>
       ${example()}<section class="bm-panel bm-sample"></section>
       <section class="bm-panel bm-sealed"><div><h2>另外三位保留对手</h2>
       <p>比赛前已封存程序。新大师平均比旧大师${pp(sealed.delta)}，差值的约 95% 区间为 ${fix(sealed.lo)} 至 ${fix(sealed.hi)} 个百分点。</p>
       <p>每版 ${num(sealed.gamesPerVersion)} 局，只计这三位，不并入公开成绩。已使用过的题目下次会换掉。</p></div>
       <div class="bm-stats">${metric('新大师',pct(sealed.newPct),'bm-blue')}${metric('旧大师',pct(sealed.oldPct))}</div></section>`;
     drawChart();showReplay();
   }
   function reset(){
     trial=null;fresh=false;mode='windows';
     const range=data().focus;
     position=range.a-1;
     at=data().windows.findIndex(d=>d.b>=range.b);
     draw();
   }
   view.onchange=e=>{
     if(e.target.matches('.bm-size select')){
       size=Number(e.target.value);q('.bm-copy')?.remove();
     }
   };
   view.onclick=async e=>{
     const b=e.target.closest('button');if(!b||b.disabled)return;
     const t=b.dataset;
     if(t.group){key=t.group;selected='';reset();return;}
     if(t.rival!==undefined){selected=t.rival;reset();return;}
     if(t.mode){mode=t.mode;q('.bm-panel').innerHTML=report();drawChart();return;}
     if(t.pos!==undefined){position=+t.pos;showReplay();return;}
     switch(t.bm){
       case 'wolf':
         key='E';selected='e-wolf';reset();
         q('.bm-sample').scrollIntoView({block:'start'});return;
       case 'play':return challenge(active());
       case 'export':return download('大师体检-第1期',S);
       case 'trace':return download('陪练-'+trial.id+'-'+trial.seed,trial);
       case 'prompt':{
         const task={A:'比较前后各 32 局',B:'统计全场胜率',C:'比较前 8 局和最后 8 局',D:'比较第 25–32、33–40、57–64 局',E:'比较第 1–20、21–40、41–64 局',F:'比较开场和最后各 16 局'}[key];
         const advice=size===64?'仅试一场，不判断策略强弱。':'报告专项计分窗口和全程成绩，解释 95% 区间。若有两版，用 compare_versions 比较同批次差值。证据不足就直说。';
         const r=rival(),txt=`请用 DiceLab MCP 查规则和额度，让我选择一版或两版打法，与「${r.name}」（scenario=${r.id}）试打。先用 run_series 预估额度（games=${size}，dry_run=true），说清每版 ${size/64} 场、每场 64 局和合计新增局数。我确认后按相同起始批次运行。${task}。${advice}用 get_results 讲一局真实叫法。暂不定稿。`;
         let zone=q('.bm-copy');
         if(!zone){zone=document.createElement('div');zone.className='bm-copy';q('.bm-rival').append(zone);}
         zone.innerHTML='<textarea readonly aria-label="可复制的试赛指令"></textarea><p role="status"></p>';
         const box=zone.firstElementChild;box.value=txt;box.select();
         try{await navigator.clipboard.writeText(txt);zone.lastElementChild.textContent='指令已复制，粘贴给接好 MCP 的助手。';}
         catch{zone.lastElementChild.textContent='指令已选中，请复制给接好 MCP 的助手。';}
         return;
       }
       case 'prev':position--;break;
       case 'next':position++;break;
       case 'lost':do{position=(position+1)%64;}while(trial.rows[position].current.win);break;
       case 'rerun':{
         b.disabled=true;b.textContent='正在对战…';
         const id=active(),orig=trial;
         await new Promise(resolve=>setTimeout(resolve,24));
         if(!view.isConnected||active()!==id||trial!==orig)return;
         trial=B.series(id,crypto.getRandomValues(new Uint32Array(1))[0]);fresh=true;position=0;break;
       }
       default:return;
     }
     showReplay();
   };
   reset();
   const resize=new ResizeObserver(()=>{if(view.isConnected&&q('.bm-chart'))drawChart();});
   resize.observe(view);
   window.addEventListener('hashchange',()=>resize.disconnect(),{once:true});
 }
 return {render,methods};
})();
