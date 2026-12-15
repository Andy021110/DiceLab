// The nine archived CPU runs share an update schedule. Join their traces by
// completed episodes, never by display index. Missing evaluations stay missing.
(() => {
  'use strict';
  const histories=window.LAB.historyLabels;
  const colors=['#285ac9','#13877e','#bf6b27'];
  const metrics={
    win_rate:['开发集胜率','对固定概率对手的胜率','每次评测用同一批 1,024 副骰子，双方交换先后手，共 2,048 局。概率对手参与过训练。'],
    entropy:['策略熵','动作分布的平均熵','以自然对数计算，单位为 nat。熵越低，模型把概率集中在越少的动作上。'],
    policy_loss:['策略损失','PPO 策略损失','裁剪后的策略目标取负值。数值会随批次和优势估计波动，不能直接衡量胜率。'],
    value_loss:['价值损失','价值预测的均方误差','比较价值头的预测和该座位的终局回报。误差下降只反映训练样本上的拟合。'],
    sps:['吞吐量','每秒完成的训练局数','单次更新的对局数除以该步采样和更新耗时，不含阶段评测。多个训练进程可能同时占用 CPU。']
  };
  const state={mode:'history',range:false,smooth:true,tail:0,step:null,sort:'win_rate',desc:true};
  const fmt=n=>n.toLocaleString('zh-CN');
  const esc=s=>String(s).replace(/[&<>"]/g,c=>'&#'+c.charCodeAt(0)+';');
  const val=(v,key)=>!Number.isFinite(v)?'—':key==='win_rate'?(v*100).toFixed(2)+'%':key==='sps'?fmt(Math.round(v)):v.toFixed(key==='entropy'?3:4);
  const mean=xs=>xs.reduce((a,b)=>a+b,0)/xs.length;
  const last=a=>a[a.length-1];
  const press=b=>'aria-pressed="'+!!b+'"';
  const swatch=i=>`<i class="cv-swatch cv-i${i}" style="--hue:${colors[i]}" aria-hidden="true"></i>`;
  const svg=(path,size=17)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${path}"/></svg>`;
  function chartData(runs,run,key,win){
    const hs=Object.keys(histories).filter(h=>runs.some(r=>r.history===h));
    let groups=hs.map((h,i)=>({label:histories[h],id:h,i,rs:runs.filter(r=>r.history===h).sort((a,b)=>a.seed-b.seed)}));
    if(state.mode==='seeds'){
      groups=runs.filter(r=>r.history===run.history).sort((a,b)=>a.seed-b.seed).map((r,i)=>({label:'种子 '+r.seed,id:r.id,i,rs:[r]}));
    }
    if(state.mode==='single')groups=[{label:run.label,id:run.id,i:0,rs:[run]}];
    return groups.map(g=>{
      const rows=new Map();
      for(const r of g.rs){
        let sum=0;
        r.trace.forEach((t,i)=>{
          if(!Number.isFinite(t[key]))return;
          let v=t[key];
          if(win>1){
            sum+=v;
            if(i>=win)sum-=r.trace[i-win][key];
            v=sum/Math.min(i+1,win);
          }
          if(!rows.has(t.episodes))rows.set(t.episodes,{episode:t.episodes,step:t.step??(i+1),values:[]});
          rows.get(t.episodes).values.push(v);
        });
      }
      const points=Array.from(rows.values()).filter(p=>p.values.length===g.rs.length).sort((a,b)=>a.episode-b.episode);
      for(const p of points){
        p.avg=mean(p.values);
        p.lo=Math.min(...p.values);p.hi=Math.max(...p.values);
      }
      return {...g,points};
    });
  }
  function scale(series,key,band){
    const xs=series.flatMap(g=>g.points.flatMap(p=>band?[p.lo,p.hi]:[p.avg]));
    let low=Math.min(...xs),high=Math.max(...xs);
    const span=high-low||Math.abs(high)*.1||1;
    low-=span*.055;high+=span*.055;
    if(key!=='policy_loss')low=Math.max(0,low);
    const base=10**Math.floor(Math.log10((high-low)/6));
    const gap=(key==='win_rate'&&high-low>.5) ? .1 : base*[1,1.5,2,2.5,3,4,5,6,8,10].find(f=>f*base*6>=high-low-1e-12);
    low=Math.floor(low/gap+.00000001)*gap;
    high=Math.ceil(high/gap-.00000001)*gap;
    const ticks=Array.from({length:Math.round((high-low)/gap)+1},(_,i)=>Number((low+i*gap).toPrecision(10)));
    const decimals=Math.max(0,-Math.floor(Math.log10(gap)))+Number(Math.abs(gap/base-Math.round(gap/base))>.0001);
    const label=y=>key==='win_rate'?(y*100).toFixed(Math.max(0,decimals-2))+'%':key==='sps'?fmt(Math.round(y)):y.toFixed(decimals);
    return {ticks,label,project:y=>(high-y)/(high-low)*100};
  }
  function chart(series,key,start,end,band){
    const scaleY=scale(series,key,band),y=scaleY.project;
    const x=p=>100*(p.step-start)/(end-start);
    const coord=(p,k)=>(x(p)*10).toFixed(2)+' '+(y(p[k])*3).toFixed(2);
    const path=(ps,k)=>ps.map(p=>coord(p,k)).join('L');
    const xt=Array.from({length:7},(_,i)=>Math.round((end-start)*i/6+start));
    const reference=key==='win_rate'?.5:key==='policy_loss'?0:null;
    const ygrid=scaleY.ticks.map(t=>`<div class="cv-row ${t===reference?'cv-ref':''}" style="top:${y(t)}%"><span>${scaleY.label(t)}</span></div>`).join('');
    const xgrid=xt.map((t,i)=>`<div class="cv-col ${i%2?'cv-minor':''}" style="left:${x({step:t})}%"><span>${fmt(t)}</span></div>`).join('');
    const cr=reference!=null&&y(reference)>0&&y(reference)<100&&!scaleY.ticks.includes(reference)?
      `<div class="cv-row cv-ref" style="top:${y(reference)}%"></div>`:'';
    const fills=band?series.map(g=>
      `<path d="M${path(g.points,'hi')}L${path([...g.points].reverse(),'lo')}Z" fill="${colors[g.i]}" opacity=".1"/>`).join(''):'';
    const strokes=[...series].reverse().map(g=>`<path d="M${path(g.points,'avg')}" fill="none" stroke="${colors[g.i]}" stroke-width="${g.points.length<100?2.35:1.4}" vector-effect="non-scaling-stroke" stroke-linejoin="round" stroke-linecap="round"/>`).join('');
    const marks=series.map(g=>g.points.length>60?'':g.points.map(p=>`<b class="cv-point cv-i${g.i}" style="left:${x(p)}%;top:${y(p.avg)}%;--hue:${colors[g.i]}"></b>`).join('')).join('');
    const cursor=series.map(g=>`<b class="cv-dot cv-i${g.i}" style="--hue:${colors[g.i]}"></b>`).join('');
    const width=series[0].points.length;
    const html=`<div class="cv-chart"><div class="graph" aria-label="${metrics[key][1]}，用左右方向键查看各步读数" role="slider" tabindex="0"
      aria-valuemin="${series[0].points[0].step}" aria-valuemax="${end}">
      ${ygrid}${xgrid}${cr}
      <svg class="cv-plot" viewBox="0 0 1000 300" preserveAspectRatio="none" aria-hidden="true">${fills}${strokes}</svg>
      ${marks}<div class="cv-guide">${cursor}</div>
    </div></div>`;
    return {html,x,y,width,hasReference:reference!=null&&y(reference)>=0&&y(reference)<=100};
  }
  function csv(series,key,win){
    const rows=['series,metric,trailing_steps,update,episodes,n_runs,mean,min,max,run_ids,values'];
    for(const g of series)for(const p of g.points){
      rows.push([g.id,key,win,p.step,p.episode,p.values.length,p.avg,p.lo,p.hi,g.rs.map(r=>r.id).join('|'),p.values.join('|')].join(','));
    }
    const a=document.createElement('a'),url=URL.createObjectURL(new Blob([rows.join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'}));
    a.href=url;a.download=`DiceLab-${key}-${state.mode}.csv`;a.click();
    setTimeout(()=>URL.revokeObjectURL(url),3000);
  }
  function terminal(runs,run,icon){
    const end=runs.map((r,index)=>{
      const data={...last(r.trace),index,id:r.id,label:r.label,history:r.history,seed:r.seed};
      data.win_rate=last(r.trace.filter(t=>Number.isFinite(t.win_rate)))?.win_rate;
      return data;
    });
    const {sort,desc}=state;
    end.sort((a,b)=>(desc?-1:1)*(a[sort]-b[sort])||a.index-b.index);
    const cols=Object.keys(metrics);
    const labels={...metrics,sps:['吞吐量（局/秒）']};
    return `<div class="cv-scroll" tabindex="0" aria-label="训练终点对照，可横向滚动"><table>
      <thead><tr><th>可见叫骰 · 种子</th>
      ${cols.map(k=>`<th aria-sort="${k!==sort?'none':desc?'descending':'ascending'}"><button data-sort="${k}">${labels[k][0]}
        ${k===sort?svg(desc?'M12 4v16m-6-6 6 6 6-6':'M12 20V4m-6 6 6-6 6 6',15):svg('M8 20V4L4 8m12-4v16l4-4',14)}</button></th>`).join('')}<th>操作</th></tr></thead>
      <tbody>${end.map(r=>{
        const color=colors[Object.keys(histories).indexOf(r.history)];
        const selected=r.id===run.id&&state.mode==='single';
        return `<tr class="${selected?'cv-selected':''}"><td><button data-cmd="open-run" data-arg="${r.index}" title="查看${esc(r.label)}单次训练"><i style="background:${color}"></i>${esc(r.label)}</button></td>
         ${cols.map(k=>k==='win_rate'?`<td><span class="cv-tablebar"><i><b style="background:${color};width:${r.win_rate*100}%"></b></i>${val(r[k],k)}</span></td>`:`<td>${val(r[k],k)}</td>`).join('')}
         <td><button type="button" class="cv-open nm-cv" data-cmd="try-sample" data-arg="${r.id}">看下一步</button><button class="cv-open" data-cmd="open-run" data-arg="${r.index}">${selected?'正在查看':'查看曲线'}${icon('next',14)}</button></td></tr>`;
      }).join('')}</tbody></table></div>`;
  }
  function selectRun(){state.mode='single';state.step=null;}
  function render(opts){
    const {app,lab,run,metric:key,icon}=opts;
    if(!run||!lab?.runs?.length){app.innerHTML='<p>尚无训练记录。</p>';return;}
    const runs=lab.runs,all=last(run.trace).step||run.trace.length;
    const win=state.smooth&&key!=='win_rate'?50:1;
    const avg=state.mode==='history',single=state.mode==='single',band=avg&&state.range;
    const start=state.tail===0?0:Math.max(0,all-state.tail);
    const sets=chartData(runs,run,key,win);
    const series=sets.map(g=>({...g,points:g.points.filter(p=>p.step>=start)}));
    if(!series.length||series.some(g=>!g.points.length)){app.innerHTML='<p>所选区间没有对应测量。</p>';return;}
    const {html,x,y,width,hasReference}=chart(series,key,start,all,band);
    const [caption,title,method]=metrics[key];
    const seeds=[...new Set(runs.map(r=>r.seed))].sort((a,b)=>a-b);
    const sideTitle=avg?seeds.length+' 个种子的均值':single?'单次读数':histories[run.history];
    const schedule=key==='win_rate'?'首步及每 100 步评测':'每步记录'+(win>1?'，取最近 50 步均值，起始不足 50 步时按已有步数计算':'，无平滑');
    const chosen=single?`<select id="run" aria-label="选择单次训练">${runs.map(r=>`<option value="${esc(r.id)}" ${r===run?'selected':''}>${esc(r.label)}</option>`).join('')}</select>`:
      `<select id="run" aria-label="查看单次训练"><option value="" selected disabled>查看单次训练</option>${runs.map(r=>`<option value="${esc(r.id)}">${esc(r.label)}</option>`).join('')}</select>`;
    const modes=[['history','叫骰记录对比'],['seeds','种子对照'],['single','单次训练']];
    const chooseHistory=state.mode==='seeds'?`<label class="cv-select"><select data-cv-history aria-label="选择模型可见的叫骰记录">${Object.entries(histories).map(([h,n])=>`<option value="${h}" ${h===run.history?'selected':''}>${n}</option>`).join('')}</select>${icon('down',15)}</label>`:'';
    const keyLegend=series.map(g=>`<span class="cv-series">${swatch(g.i)}${esc(g.label)}</span>`).join('');
    // The three rows refer to one public position, before a fourth bid or a challenge.
    const calls=['3 个 5','4 个 5','4 个 6'];
    const example=series.map(g=>`<div class="cv-case"><span class="cv-series">${swatch(g.i)}${esc(g.label)}</span>
        <span class="cv-visible">${calls.slice(g.id==='last'?-1:g.id==='two'?-2:0).join(' → ')}</span></div>`).join('');
    const switches=`${avg?`<label class="cv-check"><input type="checkbox" data-cv-band ${band?'checked':''}>种子范围</label>`:''}
       ${key!=='win_rate'?`<label class="cv-check"><input type="checkbox" data-cv-smooth ${win>1?'checked':''}>50 步均值</label>`:''}`;
    const span=`<label class="cv-select cv-time"><select aria-label="显示区间" data-cv-time>${[[0,'全部步数'],[1500,'后半程'],[600,'后 20%']].map(([v,t])=>`<option value="${v}" ${v===state.tail?'selected':''}>${t}</option>`).join('')}</select>${icon('down',14)}</label>`;
    const intro=avg?`每组模型独立训练 ${seeds.length} 次，曲线为同一步的均值。${band?'阴影为种子最小值到最大值。':''}`:
      single?`训练种子 ${run.seed}，模型可见${histories[run.history]}。`:`各模型看到的叫骰记录范围相同，分别使用训练种子  ${seeds.join('、')}。`;
    app.innerHTML=`<div class="cv">
      <div class="cv-head"><div><h1>训练曲线</h1><p>双人五骰 · PPO 自我对弈 · ${runs.length} 个批次，每批 ${fmt(run.episodes)} 局</p></div>
        <div class="cv-actions"><label class="cv-select">${chosen}${icon('down',16)}</label>
        <button class="cv-primary" data-cv-csv>${icon('download',16)}<span>导出<span class="cv-export-kind">曲线</span> CSV</span></button></div></div>
      <section class="cv-surface">
       <div class="cv-strip"><div class="cv-metrics" role="group" aria-label="训练指标">
        ${Object.keys(metrics).map(k=>`<button data-cmd="metric" data-arg="${k}" ${press(k===key)}>${metrics[k][0]}</button>`).join('')}
       </div>
       <div class="cv-modes" role="group" aria-label="曲线对照方式">${modes.map(([m,n])=>`<button data-cv-mode="${m}" ${press(m===state.mode)}>${n}</button>`).join('')}</div></div>
       <div class="cv-grid">
        <div class="cv-left"><div class="cv-chart-head"><h2>${title}</h2><div class="cv-controls">${chooseHistory}${span}</div></div>
         ${avg?`<div class="cv-keys cv-seen"><span>模型能看到哪些叫骰？<small>假设本局双方共叫了 3 次</small></span><div>${switches}</div></div>
         <div class="cv-examples" role="group" aria-label="双方轮流叫骰后，每组模型能看到的记录">${example}</div>`:
         `<div class="cv-keys"><div>${keyLegend}</div><div>${switches}</div></div>`}
         ${html}<div class="cv-foot"><span>每条曲线 ${fmt(width)} 个读数${hasReference?(key==='win_rate'?' · 虚线 50%':' · 虚线 0'):''}</span><span>训练步数</span></div>
        </div>
        <aside class="cv-inspect" aria-label="选中步数的读数">
          <div class="cv-at"><button data-cv-skip="-1" aria-label="上一个观测点">${icon('prev',16)}</button>
          <strong data-cv-position></strong><button data-cv-skip="1" aria-label="下一观测点">${icon('next',16)}</button></div>
          <div class="cv-progress"></div>
          <div class="cv-label"><span>${sideTitle}</span><button data-cv-end>回到终点${svg('M4 6l7 6-7 6m7-12 7 6-7 6M20 5v14',14)}</button></div>
          <div class="cv-values"></div>
          <div class="cv-readme"></div>
        </aside>
       </div>
       <div class="cv-note">${icon('help',16)}<div>${intro}${schedule}。${method}${key==='win_rate'?' 固定开发集仅用于跟踪训练。':''}</div></div>
      </section>
      <section class="cv-surface cv-table"><div class="cv-table-head"><div><h2>终点对照</h2><p>模型名末尾的数字是训练种子。下表为第 ${fmt(all)} 步的原始读数，按列标题可排序。胜率条标出 50%。</p></div>
      <button class="cv-secondary" data-cmd="trace" title="导出${esc(run.label)}的全部观测记录">${icon('download',16)}${esc(run.label)} JSON</button></div>
      <div data-cv-terminal>${terminal(runs,run,icon)}</div></section>
      <details class="cv-method"><summary>训练配置与计算口径</summary>
       <p>每次叫骰都算一次，包括自己和对手的叫骰。每局重新计数，记录不足时就看已有的全部叫骰。三组模型都能看到自己的骰子、先后手和 1 是否万能，都看不到对手的骰子。</p>
       <p>${esc(lab.hardware)}，每步完成 1,024 局，每步更新 3 轮。双人各五颗骰，三个起叫，叫 1 后取消万能。每批取最后一个检查点，训练种子为 ${seeds.join('、')}。</p>
       <p>开发集评测随机种子固定为 99991，对手按 50% 概率门槛决定是否开骰。种子范围展示各次训练的差异，不能解释为置信区间。独立测试和配对区间见<a href="#tests">实验结果</a>。</p>
       <p>曲线 CSV 按当前范围和指标导出，保留组成均值的批次和读数。原始批次 JSON 取自训练日志中的五项指标，未做时间平滑。数值采用归档精度。</p>
      </details></div>`;
    const root=app.querySelector('.cv'),q=s=>root.querySelector(s);
    const plot=q('.graph'),guide=q('.cv-guide'),dots=guide.querySelectorAll('.cv-dot');
    const steps=series[0].points;
    let current=-1;
    function locate(index){
      index=Math.max(0,Math.min(index,width-1));
      if(index===current)return;
      current=index;
      const p=steps[index];
      state.step=p.step;
      guide.style.left=x(p)+'%';
      q('[data-cv-position]').textContent='第 '+fmt(p.step)+' 步';
      q('.cv-progress').textContent='累计 '+fmt(p.episode)+' 局';
      q('[data-cv-end]').disabled=index===width-1;
      q('[data-cv-skip="-1"]').disabled=!index;
      q('[data-cv-skip="1"]').disabled=index===width-1;
      const points=series.map(g=>g.points[index]);
      const label=points.map((u,i)=>series[i].label+' '+val(u.avg,key)).join('，');
      plot.setAttribute('aria-valuenow',String(p.step));
      plot.setAttribute('aria-valuetext','第 '+p.step+' 步，'+label);
      q('.cv-values').innerHTML=points.map((u,i)=>{
        const g=series[i];
        dots[i].style.top=y(u.avg)+'%';
        const extra=avg?'范围 '+val(u.lo,key)+' – '+val(u.hi,key):win>1?'该步原值 '+val(g.rs[0].trace[u.step-1][key],key):'';
        return `<div><div><span class="cv-series">${swatch(g.i)}${esc(g.label)}</span><b>${val(u.avg,key)}</b></div>${extra?'<small>'+extra+'</small>':''}</div>`;
      }).join('');
      let summary='';
      if(key==='win_rate'&&avg&&points.length===3){
        const diff=(points[0].avg-points[2].avg)*100;
        const above=points[0].values.filter((v,i)=>v>points[2].values[i]).length;
        summary=`看本局全部叫骰的模型，平均胜率${Math.abs(diff)<.005?'与只看最近 1 次叫骰的模型相同':'比只看最近 1 次叫骰的模型'+(diff>0?'高':'低')+' <b>'+Math.abs(diff).toFixed(2)+'</b> 个百分点'}。${seeds.length} 组种子中，前者有 ${above} 组领先。`;
      }else if(single){
        const delta=p.avg-steps[0].avg;
        summary=`与图中首个观测点相比，${caption}${Math.abs(delta)<1e-10?'未变':(delta>0?'上升 ':'下降 ')+'<b>'+(key==='win_rate'?(Math.abs(delta)*100).toFixed(2):val(Math.abs(delta),key))+'</b>'+(key==='win_rate'?' 个百分点':'')}。`;
      }else{
        const values=points.map(t=>t.avg),gap=Math.max(...values)-Math.min(...values);
        summary=`该步最高值与最低值相差 <b>${key==='win_rate'?(100*gap).toFixed(2)+' 个百分点':val(gap,key)}</b>。`;
      }
      q('.cv-readme').innerHTML=summary;
    }
    function near(step){
      let a=0,b=width-1;
      while(a<b){const mid=(a+b)>>1;if(steps[mid].step<step)a=mid+1;else b=mid;}
      return a>0&&steps[a].step-step>step-steps[a-1].step?a-1:a;
    }
    locate(near(state.step??all));
    function point(e){
      const rect=plot.getBoundingClientRect();
      locate(near(start+(all-start)*(e.clientX-rect.left)/rect.width));
    }
    plot.onpointerdown=e=>{if(e.isPrimary){point(e);plot.setPointerCapture(e.pointerId);}};
    plot.onpointermove=e=>{if(e.isPrimary)point(e);};
    plot.onkeydown=e=>{
      const dir={ArrowLeft:-1,ArrowRight:1,ArrowDown:-1,ArrowUp:1,PageDown:-10,PageUp:10,Home:-width,End:width}[e.key];
      if(dir){e.preventDefault();locate(current+dir*(e.shiftKey?10:1));}
    };
    const redraw=selector=>{render(opts);app.querySelector(selector)?.focus({preventScroll:true});};
    root.addEventListener('click',e=>{
      const b=e.target.closest('button');
      if(!b)return;
      const d=b.dataset;
      if(d.cmd==='open-run')selectRun();
      if(d.cvMode){state.mode=d.cvMode;redraw('[data-cv-mode="'+d.cvMode+'"]');}
      else if(d.cvSkip)locate(current+Number(d.cvSkip));
      else if('cvEnd' in d)locate(width-1);
      else if('cvCsv' in d)csv(series,key,win);
      else if(d.sort){
        state.desc=d.sort===state.sort?!state.desc:true;state.sort=d.sort;
        q('[data-cv-terminal]').innerHTML=terminal(runs,run,icon);
        q('[data-sort="'+d.sort+'"]').focus({preventScroll:true});
      }
    });
    root.addEventListener('change',e=>{
      const t=e.target;
      if(t.id==='run')selectRun();
      else if(t.matches('[data-cv-time]')){state.tail=Number(t.value);state.step=null;redraw('[data-cv-time]');}
      else if(t.matches('[data-cv-band]')){state.range=t.checked;redraw('[data-cv-band]');}
      else if(t.matches('[data-cv-smooth]')){state.smooth=t.checked;redraw('[data-cv-smooth]');}
      else if(t.matches('[data-cv-history]')){
        const next=runs.find(r=>r.history===t.value&&r.seed===run.seed)||runs.find(r=>r.history===t.value);
        opts.changeRun(next.id);
        app.querySelector('[data-cv-history]')?.focus({preventScroll:true});
      }
    });
  }
  window.TrainingView=Object.freeze({render,selectRun});
})();
