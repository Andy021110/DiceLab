/* Host entry. No network, storage writes or execution of imported strategy code. */
(()=>{
  'use strict';
  const modes=['累计胜率','分段胜率','标签 0 占比'];
  const scenes={switch:'中途换招',ppo:'本局全部叫骰 · 17',probability:'概率型',unseen29:'本局全部叫骰 · 29',mirror:'双方学习','coach-read':'识招教练','coach-scout':'研判教练','coach-guard':'守衡教练','coach-net':'锐锋教练','coach-peak':'应变教练'};
  for(const rival of window.BenchEngine?.roster||[])scenes[rival.id]=rival.name+'陪练';
  const col=['#295ccb','#108379','#b96221','#8650ab','#64758c','#b04062'];
  const esc=v=>String(v).replace(/[&<>"']/g,s=>'&#'+s.charCodeAt(0)+';');
  const fmt=v=>v.toLocaleString('zh-CN'), pct=v=>v==null?'—':(100*v).toFixed(2)+'%';
  const group=j=>[j.scenario,j.batch,j.games].join('/');
  const title=j=>scenes[j.scenario]+' · 批次 '+j.batch;
  let dataset=null;
  const isExample=d=>d.project==='switch-study'&&d.versions.length===3&&d.versions[0]?.digest==='10c5ac3a598864486096c753765ea200ad0b7c828fe9409ca2feee7b53c23ea6'&&d.versions[1]?.digest==='ce8e92ab2cb0a3e7a4a8eb075fe7f7fafd8d4816d312f473258fcc6b9e149cf8'&&d.versions[2]?.digest==='f5b9a38a094d0f0bdf62a5ac301498ce43cb89cf788c816fd1d30df71e791194';
  function check(d){
    function demand(v){if(!v)throw new Error('记录格式或计数不一致，请导入完整的研究 JSON。')}
    const nat=x=>Number.isSafeInteger(x)&&x>=0;
    demand(d?.schema==='dicelab.research.1'&&Array.isArray(d.versions)&&Array.isArray(d.experiments));
    demand([d.limit,d.used,d.available,d.reserved].every(nat)&&d.limit===d.used+d.available+d.reserved);
    const vs=new Set(), runs=new Set(),cells=new Set();
    for(const v of d.versions){
      demand(nat(v.v)&&v.v>0&&!vs.has(v.v)&&typeof v.note==='string'&&v.note.length<=280&&
        typeof v.digest==='string'&&/^[a-f0-9]{64}$/.test(v.digest)&&(!v.source||typeof v.source==='string'));
      vs.add(v.v);
    }
    let total=0,pending=0;const grids=new Map();
    for(const j of d.experiments){
      demand(vs.has(j.version)&&typeof j.scenario==='string'&&Object.prototype.hasOwnProperty.call(scenes,j.scenario)&&
        nat(j.games)&&j.games<=5000&&j.games>0&&nat(j.batch)&&!runs.has(j.experiment)&&typeof j.experiment==='string'&&/^E\d{4,6}$/.test(j.experiment)&&
        ['done','pending','failed'].includes(j.status));
      const bench=window.BenchEngine?.find(j.scenario);
      if(bench)demand(j.games===64&&j.batch>=1&&j.batch<=99999);
      runs.add(j.experiment);
      const key=group(j)+'/'+j.version;
      demand(!cells.has(key));cells.add(key);
      if(j.status==='pending')pending+=j.games;else total+=j.games;
      if(j.status!=='done')continue;
      demand(j.verified===true&&typeof j.hash==='string'&&/^[a-f0-9]{64}$/.test(j.hash)&&Array.isArray(j.blocks));
      if(bench)demand(j.blocks.length===16&&j.blocks.every(x=>x?.[0]===4));
      let n=0,w=0;
      for(const x of j.blocks){
        demand(Array.isArray(x)&&x.length===4&&x.every(nat)&&x[0]>0&&x[1]<=x[0]&&x[2]<=x[3]&&x[3]<=x[0]);
        n+=x[0]; w+=x[1];
      }
      demand(n===j.games&&w===j.wins&&j.blocks.length<=50);
      const spacing=j.blocks.map(x=>x[0]).join(',');
      demand(!grids.has(group(j))||grids.get(group(j))===spacing);
      grids.set(group(j),spacing);
    }
    demand(total===d.used&&pending===d.reserved);
    if(d.final)demand(d.versions.some(v=>v.v===d.final.version&&v.digest===d.final.digest)&&
        d.experiments.some(e=>e.experiment===d.final.experiment&&e.version===d.final.version&&e.status==='done'));
    return d;
  }
  const guide=()=>'<div class="rules"><p>这里记录程序改版和研究对局。相同场景、批次和局数的不同版本使用同一序列的骰子与先手安排，每局重新发骰。</p><p>累计胜率从首局算到选定位置，分段胜率只统计当前区间。标签 0 是程序可选的选招记录，本例代表选择「四个 1」打法。标签不一定等于实际叫出的动作。</p><p>定稿由提交者选择。均值只在可比条件一致时展示，不能当作隐藏赛成绩。研究局数包含探索成本；正式评测单独计算。</p><p>浏览器仅查看记录。通过本机研究工具提交代码、运行和核验，再导入生成的 report.json。导入只检查字段和计数，重放需要本机裁判。</p></div>';
  // The action log is a sidecar for one verified built-in report only.
  function tracesFor(d){
    const archive=window.DiceStudyActions;
    if(!archive||!isExample(d)||d.experiments.length!==12||
       JSON.stringify(d)!==JSON.stringify(window.DiceResearchData))return null;
    return d.experiments.every(e=>{
      const log=archive[e.experiment];
      return log&&log.hash===e.hash&&log.digest===d.versions.find(v=>v.v===e.version)?.digest;
    })?archive:null;
  }
  function decode(log){
    const bytes=atob(log.rows),rows=[];
    for(let i=0;i<bytes.length;){
      const flags=bytes.charCodeAt(i++),end=bytes.indexOf('\0',i);
      if(end<0)return [];
      rows.push({seat:flags&1,winner:(flags>>1)&1,tags:[(flags>>2)&1,(flags>>3)?(flags>>3)-1:null],
        actions:Array.from(bytes.slice(i,end+1),a=>a.charCodeAt(0))});
      i=end+1;
    }
    return rows;
  }
  // Keep each 64-game match intact. The chart below always reopens exactly one
  // batch. Its cumulative line never continues into a second match.
  function seriesIndex(finished){
    const rivals=new Map();
    for(const e of finished){
      if(!window.BenchEngine?.find(e.scenario))continue;
      if(!rivals.has(e.scenario))rivals.set(e.scenario,{byVersion:new Map(),batches:new Set()});
      const {byVersion,batches}=rivals.get(e.scenario);
      batches.add(e.batch);
      if(!byVersion.has(e.version))byVersion.set(e.version,new Map());
      byVersion.get(e.version).set(e.batch,e);
    }
    for(const [id,r] of rivals)if(r.batches.size<16)rivals.delete(id);
    return rivals;
  }
  function renderSeries(el,rivals,initial,icon,openBatch){
    const q=s=>el.querySelector(s);
    const picker=(attr,label)=>`<label>${label}<span class="ra-filter"><select data-sr-${attr} aria-label="${label}"></select>${icon('down',15)}</span></label>`;
    el.innerHTML=`<div class="rx-heading"><h2>多场对比</h2><small>每场 64 局，开场清空双方记忆</small></div>
      <div class="rx-sr-tools">${picker('rival','专项陪练')}${picker('base','对照版')}${picker('test','待测版')}
        <div class="rx-sr-range"><span>批次范围</span><div><input type="number" min="1" max="99999" step="1" data-sr-from aria-label="起始批次"> 至 <input type="number" min="1" max="99999" step="1" data-sr-to aria-label="结束批次"></div></div>
      </div>
      <div data-sr-summary aria-live="polite"></div>
      <div class="rx-sr-foot"><small data-sr-note></small><button class="ra-link" data-sr-open>查一场 ${icon('down',15)}</button></div>`;
    const rival=q('[data-sr-rival]'),base=q('[data-sr-base]'),test=q('[data-sr-test]'),
      from=q('[data-sr-from]'),to=q('[data-sr-to]'),out=q('[data-sr-summary]'),
      note=q('[data-sr-note]'),open=q('[data-sr-open]');
    for(const id of rivals.keys())rival.add(new Option(scenes[id],id));
    if(rivals.has(initial))rival.value=initial;
    let previous;
    function choose(){
      const {byVersion,batches}=rivals.get(rival.value);
      const vs=Array.from(byVersion.keys()).sort((a,b)=>a-b);
      test.replaceChildren();base.replaceChildren(new Option('不对比','0'));
      for(const v of vs){
        test.add(new Option('V'+v,v));
        base.add(new Option('V'+v,v));
      }
      test.value=previous=String(vs.at(-1));base.value=String(vs.at(-2)||0);
      base.disabled=vs.length===1;
      from.value=Math.min(...batches);to.value=Math.max(...batches);
      draw();
    }
    function draw(){
      if(base.value===test.value)base.value=previous;
      previous=test.value;
      for(const o of base.options)o.disabled=o.value===test.value;
      const id=rival.value, {byVersion}=rivals.get(id),a=byVersion.get(+base.value),b=byVersion.get(+test.value);
      const lo=from.valueAsNumber,hi=to.valueAsNumber;
      open.hidden=true;open.onclick=null;note.textContent='';
      if(!Number.isInteger(lo)||!Number.isInteger(hi)||lo<1||lo>hi||hi>99999){
        out.textContent='请填写 1 到 99,999 的整数，起始批次不能晚于结束批次。';
        return;
      }
      const inRange=k=>lo<=k&&k<=hi;
      const candidate=[...b.keys()].filter(inRange);
      const matched=candidate.filter(k=>!a||a.has(k)).sort((x,y)=>x-y);
      const n=matched.length;
      if(!n){
        out.textContent=a?'这两版在所选范围内没有共同完成的批次。请切换版本或调整批次范围。':'所选批次内没有已完成的记录。请调整批次范围。';
        return;
      }
      const category=window.BenchEngine.find(id).group;
      const [first,last]=window.BenchScores.config.focus[category];
      const labels={A:'熟悉对手后',B:'陌生打法',C:'刚开始交手',D:'换招后',E:'对手反制期间',F:'双方学习'};
      const subset=first!==1||last!==64;
      const range=(start,end,title,attr)=>{
        const games=(end-start+1)*n;
        const one=(map,k)=>map?map.get(k).blocks.slice((start-1)/4,end/4).reduce((t,v)=>t+v[1],0):0;
        const wins=map=>matched.reduce((sum,k)=>sum+one(map,k),0);
        const aw=wins(a),bw=wins(b),gap=100*(bw-aw)/games;
        // Mirror series_stats.py only for complete, consecutive paired samples.
        function uncertainty(){
          if(!a)return '';
          const t={16:2.13144954555977,64:1.99834054252074,256:1.96931056984987}[n];
          if(!t||n!==hi-lo+1)return '<small class="rx-ci">只展示实测差值。配对区间需连续完整的 16、64 或 256 场。</small>';
          const d=matched.map(k=>one(b,k)-one(a,k));
          const ss=d.reduce((v,x)=>v+(x-(bw-aw)/n)**2,0);
          if(!ss)return '<small class="rx-ci">每场的胜局差都相同，无法估计波动。</small>';
          const half=t*Math.sqrt(ss/(n*(n-1)))*100/(end-start+1);
          const low=+Math.max(-100,gap-half).toFixed(4),high=+Math.min(100,gap+half).toFixed(4);
          const word=low>0?'待测版领先':high<0?'待测版落后':'目前分不出高低';
          const num=x=>x.toFixed(Math.abs(x)<.005&&x!==0?4:2);
          return `<small class="rx-ci">约 95% 配对区间为 ${num(low)} 至 ${num(high)} 个百分点。<b>${word}</b></small>`;
        }
        const score=(v,w)=>`<div class="rx-sr-score"><span>V${v}</span><span class="rx-sr-bar"><i style="background:${col[(v-1)%col.length]};width:${100*w/games}%"></i></span><b>${pct(w/games)}</b><small>${fmt(w)} 胜</small></div>`;
        const magnitude=Math.abs(gap).toFixed(Math.abs(gap)<.005?4:2);
        const delta=gap===0?'两版胜率相同':`V${test.value} 比 V${base.value} ${gap>0?'高':'低'} ${magnitude} 个百分点`;
        return `<div class="rx-sr-window" data-sr-${attr}>
          <div class="rx-heading"><b>${title} · 第 ${start}–${end} 局</b><small>${a?'每版':'共'} ${fmt(games)} 局</small></div>
          ${a?score(base.value,aw):''}${score(test.value,bw)}
          ${a?`<p>${delta}</p>`:''}${uncertainty()}</div>`;
      };
      const focus=range(first,last,labels[category],'focus');
      const excluded=a?candidate.length+[...a.keys()].filter(inRange).length-2*n:0;
      const count=a?`两版共同完成 ${fmt(n)} 场，每版 ${fmt(n*64)} 局`:`V${test.value} 完成 ${fmt(n)} 场，共 ${fmt(n*64)} 局`;
      out.innerHTML=`<p class="rx-sr-count">${count}${excluded?`<small>另有 ${fmt(excluded)} 场未配对，已排除</small>`:''}</p>
        <div class="rx-sr-windows">${focus}${subset?range(1,64,'全程','all'):''}</div>`;
      note.textContent=(n<16?'目前不足 16 场，结果容易波动。':'')+
        (a?'只比较共同批次。区间按场估算，未校正多次比较。网页仅核对报告计数，正式复核用 compare_versions。':'可在同一项目用另一版复测同批次，再导入含两版的报告。');
      open.hidden=false;
      open.textContent='查看批次 '+matched[0]+' ↓';
      open.onclick=()=>openBatch(b.get(matched[0]));
    }
    rival.onchange=choose;
    base.onchange=test.onchange=from.oninput=to.oninput=draw;
    choose();
  }
  function render(ctx){
    let logs,game=1,rows=[],exp=null;
    const {app,icon,download}=ctx;
    let d=check(dataset||ctx.data||window.DiceResearchData);
    let id=null,metric=0,at=0,selected=null,items=[],groups=[],lines=[],width=0,compact=false;
    app.innerHTML='<div class="rx"><div class="research-banner"><div><h1>自主研究</h1><p data-summary></p></div>'+
      '<div class="ra-tools"><button class="ra-button" data-import>'+icon('list',17)+'导入记录</button>'+
      '<button class="ra-button solid" data-export>'+icon('download',17)+'导出记录</button>'+
      '<input type="file" hidden accept=".json,application/json" data-file></div></div>'+
      '<div class="rx-alert" role="alert" hidden></div><div data-body></div>'+
      '<div class="rx-source"><a href="#tests" class="ra-link">'+icon('prev',15)+'返回实验结果</a></div></div>';
    const root=app.querySelector('.rx'), $=s=>root.querySelector(s);
    function load(){
      logs=tracesFor(d);game=1;exp=null;
      modes[2]=isExample(d)?'四个 1 计划占比':'标签 0 占比';
      const finished=d.experiments.filter(j=>j.status==='done');
      const rivals=seriesIndex(finished);
      groups=Array.from(new Map(finished.map(x=>[group(x),x])).values());
      compact=rivals.size>0||groups.length>32||groups.length*d.versions.length>512;
      selected=d.final?.version||finished.at(-1)?.version;
      id=group(finished.find(e=>e.experiment===d.final?.experiment)||finished[0]||{});
      const tag=d.final?'V'+d.final.version+' 已定稿':'研究中';
      $('[data-summary]').textContent='双人五骰 · '+d.versions.length+' 个版本 · '+finished.length+' 组实验 · 已用 '+fmt(d.used)+' / '+fmt(d.limit)+' 局 · '+tag;
      if(!finished.length){$('[data-body]').innerHTML='<p class="rx-version">还没有完成的实验。请导入含完整对局结果的研究记录。</p>';return;}
      $('[data-body]').innerHTML=(rivals.size?'<section class="ra-surface rx-series" aria-label="多场对比"></section>':'')+
        (compact?'<div class="rx-heading rx-single"><h2>单场回查</h2><small>单独查看选定批次</small></div>':'')+
        '<section class="ra-surface rx-board"><div class="rx-top">'+
        '<div class="rx-metric">'+modes.map((m,i)=>'<button data-mode="'+i+'">'+m+'</button>').join('')+'</div>'+
        '<label class="ra-filter"><select aria-label="对照场景" data-pool>'+groups.map(g=>'<option value="'+group(g)+'">'+title(g)+' · '+fmt(g.games)+' 局</option>').join('')+'</select>'+icon('down',15)+'</label></div>'+
        '<div class="rx-grid"><div class="rx-plot"><div class="rx-heading"><h2 data-title></h2><small data-sub></small></div><div class="rx-legend"></div>'+
        '<svg class="rx-chart" role="slider" aria-label="查看对局区间" tabindex="0"></svg><div class="rx-heading"><small data-foot></small><small>对局数</small></div></div>'+
        '<aside class="rx-detail"><div class="rx-point"><button data-dir="-1" aria-label="上一段">'+icon('prev',15)+'</button><b data-at></b><button data-dir="1" aria-label="下一段">'+icon('next',15)+'</button></div>'+
        '<div class="rx-ref"><span data-range></span><button data-end>回到终点</button></div><div class="rx-scores"></div><div class="rx-info"></div></aside></div>'+
        '<div class="rx-note">'+icon('help',16)+'<span data-caption></span></div></section>'+
        (logs?'<section class="ra-surface rx-log"><div class="rx-heading"><h2>逐局叫骰记录</h2>'+
          '<div class="rx-tools"><label class="ra-filter"><select data-log-version aria-label="查看策略版本"></select>'+icon('down',15)+'</label>'+
          '<div class="rx-point"><button data-game="-1" aria-label="上一局">'+icon('prev',15)+'</button>'+
          '<label>第 <input type="number" min="1" data-game-number aria-label="输入局号"> 局</label>'+
          '<button data-game="1" aria-label="下一局">'+icon('next',15)+'</button></div></div></div>'+
          '<div data-trace aria-live="polite"></div><button data-skip class="ra-link">看计划叫 4 个 1 却直接开骰的例子 '+icon('next',14)+'</button></section>':'')+
        '<section class="ra-surface rx-results"><div class="rx-heading">'+
        (compact?'<h2>本场策略</h2><label class="ra-filter"><select data-single-version aria-label="查看本场版本"></select>'+icon('down',15)+'</label>':
          '<h2>版本对照</h2><span class="quiet">选择胜率，查看对应实验和改动</span>')+'</div>'+
        '<div class="rx-scroll"></div><div class="rx-version"></div><div class="rx-budget"></div></section>';
      if(rivals.size)renderSeries($('.rx-series'),rivals,id.split('/')[0],icon,e=>{
        id=group(e);selected=e.version;showGroup();
        $('.rx-single').scrollIntoView({block:'start'});
      });
      $('[data-pool]').value=id;
      if(isExample(d)&&d.final?.version===2&&d.experiments.length===12&&d.used===36000){
        const rate=e=>e?e.wins/e.games:null;
        const vs2=finished.filter(e=>e.version===2);
        const repeat=finished.find(e=>e.version===3&&e.scenario==='switch'&&e.batch===2);
        const transfer=finished.find(e=>e.version===3&&e.scenario==='unseen29');
        if(vs2.length===4&&repeat&&transfer){
          const avg=vs2.reduce((x,e)=>x+rate(e),0)/vs2.length;
          $('.rx-version').insertAdjacentHTML('beforebegin','<p class="rx-finding"><b>为什么定稿 V2？</b> V3 在换招复测中的胜率为 '+pct(rate(repeat))+'，换到本局全部叫骰 · 29 后为 '+pct(rate(transfer))+'。V2 在四组对照中的平均胜率为 '+pct(avg)+'。</p>');
        }
      }
      $('.rx-budget').innerHTML='<span>研究额度　已结算 <b>'+fmt(d.used)+'</b>　预留 <b>'+fmt(d.reserved)+'</b>　可用 <b>'+fmt(d.available)+'</b></span><small>仅限研究，未计入正式盲测</small>';
      $('[data-pool]').onchange=e=>{id=e.target.value;showGroup();};
      if(compact)$('[data-single-version]').onchange=e=>{selected=+e.target.value;showGroup();};
      if(logs){
        $('[data-log-version]').onchange=e=>selectVersion(+e.target.value);
        const n=$('[data-game-number]');
        n.onchange=()=>{if(n.value)game=Math.max(1,Math.min(rows.length,Math.round(+n.value)));trace()};
        n.onkeydown=e=>{if(e.key==='Enter')n.blur()};
      }
      const svg=$('.rx-chart');
      function move(e){
        const x=e.clientX-svg.getBoundingClientRect().left;
        const n=(x-width.left)/(width.w-width.left-12)*items[0].games;
        at=lines[0].reduce((best,p,k,list)=>Math.abs(p.n-n)<Math.abs(list[best].n-n)?k:best,0);
        draw();
      }
      svg.onpointerdown=move;
      svg.onpointermove=e=>{if(e.pointerType==='mouse'||e.buttons===1)move(e)};
      svg.onkeydown=e=>{
        if(['ArrowLeft','ArrowRight','Home','End'].includes(e.key)){
          e.preventDefault();at=e.key==='Home'?0:e.key==='End'?lines[0].length-1:
            Math.max(0,Math.min(lines[0].length-1,at+(e.key==='ArrowLeft'?-1:1)));draw();
        }
      };
      showGroup();
    }
    function color(v){return col[(v-1)%col.length]}
    function key(v){
      return '<button data-v="'+v+'" class="rx-name" aria-pressed="'+(selected===v)+'"><i class="rx-key s'+((v-1)%3)+'" style="--series:'+color(v)+'"></i>V'+v+(v===d.final?.version?' · 定稿':'')+'</button>';
    }
    function showGroup(){
      items=d.experiments.filter(j=>j.status==='done'&&group(j)===id).sort((a,b)=>a.version-b.version);
      if(!items.some(x=>x.version===selected))selected=items.at(-1).version;
      const g=items[0];
      if(compact){
        const versions=$('[data-single-version]');
        versions.replaceChildren(...items.map(e=>new Option('V'+e.version+' · '+pct(e.wins/e.games),e.version)));
        versions.value=selected;
      }
      if(items.length>6)items=items.filter(x=>x.version!==selected).slice(-5).concat(items.find(x=>x.version===selected)).sort((a,b)=>a.version-b.version);
      $('[data-pool]').value=id;
      at=g.blocks.length-1;
      if(metric===2&&!items.some(x=>x.blocks.some(b=>b[3])))metric=0;
      $('.rx-legend').innerHTML=items.map(x=>key(x.version)).join('');
      $('[data-title]').textContent=g.scenario==='switch'?'本局全部叫骰 · 17 换为概率型':scenes[g.scenario]+'对照';
      $('[data-sub]').textContent=g.scenario==='switch'?'第 '+fmt(g.games/2+1)+' 局更换陪练':g.scenario==='coach-scout'?'前 32 局观察，之后锁定 · 全程计分':window.BenchEngine?.find(g.scenario)?'专项陪练 · 每场 64 局，独立发骰':g.scenario==='coach-peak'?'结合公开叫骰持续调整 · 全程计分':g.scenario==='coach-read'?'每局更新对手判断 · 全程计分':'同批骰局 · 平衡先后手';
      showMetric();matrix();
    }
    function showMetric(){
      root.querySelectorAll('[data-mode]').forEach((b,i)=>{
        b.setAttribute('aria-pressed',i===metric);
        b.disabled=i===2&&!items.some(x=>x.blocks.some(b=>b[3]));
      });
      lines=items.map(e=>{
        let n=0,w=0;
        return e.blocks.map(([games,wins,tag,count])=>{
          n+=games;w+=wins;
          return {n,start:n-games+1,value:metric===0?w/n:metric===1?wins/games:count?tag/count:null,
           text:metric===0?fmt(w)+' 胜':metric===1?wins+' 胜 / '+games+' 局':count?tag+' 次 / '+count+' 局':'无标签'};
        });
      });
      $('[data-foot]').textContent='每点 '+items[0].blocks[0][0]+' 局 · 虚线 50%';
      $('[data-caption]').textContent=['同批版本使用一致的发牌与先后手顺序。累计胜率包括探索局，单批曲线不能代表未知对手上的表现。',
        '每个点只统计该段对局，便于观察对手变化前后的短期波动。切换场景可以复查同一版本的迁移表现。',
        '按程序回传的计划标签统计。内置示例中标签 0 表示选择「四个 1」打法，实际叫法仍受合法动作限制。导入版本的标签含义由作者定义。'][metric];
      draw();
    }
    function draw(){
      const svg=$('.rx-chart');if(!svg||!lines.length)return;
      const w=svg.clientWidth,h=svg.clientHeight, left=w<480?39:50, bottom=h-31, top=19;
      width={left,w};
      if(!w)return;
      const end=lines[0].length-1,total=items[0].games;
      const scaleX=n=>left+(w-left-12)*n/total, x=i=>scaleX(lines[0][i].n);
      const values=lines.flatMap(l=>l.map(p=>p.value).filter(v=>v!=null));
      const low=metric===2?0:Math.max(0,Math.floor(Math.min(.46,...values)*10-.25));
      const high=metric===2?10:Math.min(10,Math.ceil(Math.max(.54,...values)*10+.25));
      const y=v=>top+(high-10*v)/(high-low)*(bottom-top);
      const xy=lines[0][at];
      let result='';
      for(let t=low;t<=high;t++){
        if(high-low>6&&t!==5&&t!==low&&t!==high&&((t%2)||Math.abs(t-5)===1))continue;
        const q=t/10;
        result+='<line x1="'+left+'" y1="'+y(q)+'" x2="'+(w-12)+'" y2="'+y(q)+'" stroke="'+(q===.5?'#91a6cb':'#dee6f2')+'" '+(q===.5?'stroke-dasharray="4 4"':'')+'/>'+
          '<text text-anchor="end" x="'+(left-7)+'" y="'+(y(q)+4)+'">'+q*100+'%</text>';
      }
      const ticks=w<500?3:6;
      for(let i=0;i<=ticks;i++){
        const amount=Math.round(total*i/ticks),xp=scaleX(amount);
        result+='<path d="M'+xp+' '+top+'V'+bottom+'" stroke="#e0e7f1" stroke-dasharray="2 3"/><text x="'+xp+'" y="'+(bottom+21)+'" text-anchor="'+(i===ticks?'end':i?'middle':'start')+'">'+fmt(amount)+'</text>';
      }
      if(items[0].scenario==='switch'){
        const change=scaleX(total/2);
        result+='<line x1="'+change+'" y1="'+top+'" x2="'+change+'" y2="'+bottom+'" stroke="#a7773e" stroke-dasharray="4,4"/><text class="rx-mark" x="'+change+'" y="12" text-anchor="middle">换招</text>';
      }
      result+='<path d="M'+x(at)+' '+top+'V'+bottom+'" stroke="#8ea8d9"/>';
      lines.forEach((line,i)=>{
        const v=items[i].version,c=color(v);
        const path=line.map((p,j)=>p.value==null?'':((j&&line[j-1].value!=null)?'L':'M')+x(j)+' '+y(p.value)).join(' ');
        result+='<path d="'+path+'" fill="none" stroke="'+c+'" stroke-linecap="round" stroke-linejoin="round" stroke-width="'+(selected===v?2.8:1.9)+'"/>';
        for(let j=0;j<line.length;j++){
          if(line[j].value==null)continue;
          const cx=x(j),cy=y(line[j].value),r=j===at?5.6:3;
          result+='<g transform="translate('+cx+' '+cy+')" stroke="white" stroke-width="1.3" fill="'+c+'">'+
            ((v-1)%3===0?'<circle r="'+r+'"/>':'<rect x="'+(-r)+'" y="'+(-r)+'" width="'+r*2+'" height="'+r*2+'" transform="rotate('+((v-1)%3===1?0:45)+')"/>')+'</g>';
        }
      });
      svg.innerHTML=result;
      svg.setAttribute('aria-valuemin','1');svg.setAttribute('aria-valuemax',end+1);svg.setAttribute('aria-valuenow',at+1);
      svg.setAttribute('aria-valuetext',fmt(xy.n)+' 局 '+lines.map((l,i)=>'V'+items[i].version+' '+pct(l[at].value)).join('，'));
      $('[data-at]').textContent='第 '+fmt(xy.n)+' 局';
      $('[data-range]').textContent=metric===0?'从首局累计':fmt(xy.start)+' 至 '+fmt(xy.n)+' 局';
      $('[data-dir="-1"]').disabled=at===0;$('[data-dir="1"]').disabled=at===end;
      $('[data-end]').disabled=at===end;
      $('.rx-scores').innerHTML=items.map((j,i)=>'<div class="rx-pair">'+key(j.version)+'<div class="rx-score"><b>'+pct(lines[i][at].value)+'</b><small>'+lines[i][at].text+'</small></div></div>').join('');
      const p=lines.map((line,i)=>[items[i].version,line[at].value]).filter(v=>v[1]!=null);
      const focus=p.find(x=>x[0]===selected),ref=p.find(x=>x[0]!==selected);
      $('.rx-info').textContent=focus&&ref?'V'+selected+' 比 V'+ref[0]+(focus[1]>=ref[1]?' 高 ':' 低 ')+(100*Math.abs(focus[1]-ref[1])).toFixed(2)+' 个百分点。':'选择图中位置查看对应读数。';
    }
    function trace(){
      if(!logs)return;
      const e=items.find(x=>x.version===selected);
      if(e.experiment!==exp){
        exp=e.experiment;rows=decode(logs[exp]);
        $('.rx-log').hidden=rows.length!==e.games;
        $('[data-skip]').hidden=!rows.some(r=>r.tags[0]===0&&r.actions[r.seat]===0);
        $('[data-log-version]').innerHTML=items.map(x=>'<option value="'+x.version+'">V'+x.version+'</option>').join('');
        $('[data-log-version]').value=selected;
      }
      if(rows.length!==e.games)return;
      const n=$('[data-game-number]');n.value=game;n.max=e.games;
      $('[data-game="-1"]').disabled=game===1;$('[data-game="1"]').disabled=game===e.games;
      const r=rows[game-1],v='V'+selected,opp=e.scenario==='mirror'?'自适应陪练':e.scenario==='switch'?
        (game<=e.games/2?scenes.ppo:scenes.probability):scenes[e.scenario];
      const action=a=>a?'叫 '+Math.ceil(a/6)+' 个 '+((a-1)%6+1):'开骰';
      const tag=t=>t===0?'标签 0 · 优先叫 4 个 1':'标签 1 · 按概率选择';
      const plan=r.tags[0]===0&&r.actions[r.seat]===0?'对手首叫已达到或超过 4 个 1，无法再叫 4 个 1，策略改为开骰。':'计划在看牌前确定。以下是实际出手顺序。';
      $('[data-trace]').innerHTML=`<div class="rx-log-context"><span>${exp} · ${title(e)} · 共 ${fmt(e.games)} 局</span><b>${v} ${r.seat?'后手':'先手'} · ${r.winner?'负':'胜'}</b></div>
        <p class="rx-plan"><b>${v} 的计划</b>　${tag(r.tags[0])}${r.tags[1]===null?'':'<span class="rx-other-plan"><b>陪练的计划</b>　'+tag(r.tags[1])+'</span>'}</p>
        <p class="rx-tip">${plan}</p>
        <ol class="rx-track" aria-label="实际叫骰顺序">${r.actions.map((a,i)=>{
          const own=i%2===r.seat;
          return `<li class="${own?'rx-own':''}" data-action="${a}"><small>${i+1}　${own?v:opp}</small><strong>${action(a)}</strong></li>`;
        }).join('')}</ol>`;
    }
    function selectVersion(v){
      selected=v;$('.rx-legend').innerHTML=items.map(j=>key(j.version)).join('');draw();matrix();
    }
    function matrix(){
      trace();
      if(compact){
        $('[data-single-version]').value=selected;
        $('.rx-scroll').innerHTML='';
      }else drawGrid();
      const v=d.versions.find(v=>v.v===selected),e=items.find(j=>j.version===selected);
      $('.rx-version').innerHTML='<div class="rx-heading"><b>V'+selected+' · '+(v.mode==='adaptive'?'自适应策略':'固定策略')+'</b><small>'+esc(e.experiment)+'　'+fmt(e.games)+' 局　'+fmt(e.wins)+' 胜</small></div>'+
        '<p>'+esc(v.note)+'</p><small>策略指纹 '+esc(v.digest.slice(0,12))+'　·　对局指纹 '+esc(e.hash.slice(0,12))+'</small>'+
        (v.source?'<details><summary>查看策略源码</summary><pre>'+esc(v.source)+'</pre></details>':'');
    }
    function drawGrid(){
      const rows=d.versions.map(v=>{
        const cells=groups.map(g=>d.experiments.find(e=>e.status==='done'&&group(e)===group(g)&&e.version===v.v));
        const avg=cells.every(Boolean)?cells.reduce((s,e)=>s+e.wins/e.games,0)/cells.length:null;
        return '<tr><th>V'+v.v+(d.final?.version===v.v?'<span class="rx-final">定稿</span>':'')+'</th>'+
          cells.map((e,i)=>e?'<td><button data-group="'+i+'" data-version="'+v.v+'" aria-pressed="'+(id===group(e)&&selected===v.v)+'">'+pct(e.wins/e.games)+'</button></td>':'<td>—</td>').join('')+
          '<td><b>'+pct(avg)+'</b></td></tr>';
      }).join('');
      $('.rx-scroll').innerHTML='<table><thead><tr><th>版本</th>'+groups.map(g=>'<th>'+title(g)+(groups.filter(x=>title(x)===title(g)).length>1?' · '+g.games+'局':'')+'</th>').join('')+'<th>等权均值</th></tr></thead><tbody>'+rows+'</tbody></table>';
    }
    root.onclick=e=>{
      const b=e.target.closest('button');if(!b)return;const a=b.dataset;
      if('mode'in a){metric=+a.mode;showMetric()}
      if('v'in a)selectVersion(+a.v);
      if('game'in a){game+=Number(a.game);trace()}
      if('skip'in a){
        for(let i=0;i<rows.length;i++){
          const idx=(game+i)%rows.length,r=rows[idx];
          if(r.tags[0]===0&&r.actions[r.seat]===0){game=idx+1;trace();break}
        }
      }
      if('group'in a){selected=+a.version;id=group(groups[+a.group]);showGroup()}
      if('dir'in a){at=Math.min(lines[0].length-1,Math.max(0,at+Number(a.dir)));draw()}
      if('end'in a){at=lines[0].length-1;draw()}
      if('export'in a)download('research',d);
      if('import'in a)$('[data-file]').click();
    };
    $('[data-file]').onchange=async e=>{
      const file=e.target.files[0];if(!file)return;
      const error=$('.rx-alert');error.hidden=true;
      try{
        if(file.size>8*1024*1024)throw new Error('记录大于 8 MiB，请先导出更小的研究记录。');
        const incoming=check(JSON.parse(await file.text()));
        dataset=d=incoming;metric=0;load();
      }catch(err){error.textContent=err instanceof SyntaxError?'文件不是有效 JSON，已保留当前记录。':err.message;error.hidden=false}
      e.target.value='';
    };
    load();
    const resize=()=>{if(root.isConnected)draw()};
    window.addEventListener('resize',resize);
    window.addEventListener('hashchange',()=>window.removeEventListener('resize',resize),{once:true});
  }
  window.DiceResearch=Object.freeze({render,guide});
})();
