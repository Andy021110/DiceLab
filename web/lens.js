// The strategy viewer owns only the descendants of .lens. A replay may seed a
// decision without disclosing the other player's hand, future moves or result.
window.LensView = (() => {
 'use strict';
 const defaults=()=>({tab:'move',m:'full-17',other:'full-29',hand:[1,2,3,4,4],h:[17,23,24],idx:0,alt:18,
   compare:'bid',source:'sample',f:0,k:0,i:552,face:5});
 let s=defaults(),root,models,D,T,hands,records,exportData;
 const cache=new Map(),opened=new Set();
 const $=q=>root.querySelector(q), by=n=>Array.from({length:n},(_,i)=>i);
 const N=x=>x.toLocaleString('en-US'), P=x=>x>0&&x<.00005?'＜0.01%':x>.99995&&x<1?'＞99.99%':(x*100).toFixed(2)+'%';
 const sign=(v,d=2)=>Math.abs(v)<.5*10**-d?(0).toFixed(d):(v>0?'+':'−')+Math.abs(v).toFixed(d);
 const model=id=>models.find(m=>m.id===id);
 const label=id=>model(id).label;
 const dieFace=a=>(a-1)%6+1;
 const bid=a=>a?Math.ceil(a/6)+' 个 '+dieFace(a):'开骰';
 const action=a=>a?'叫 '+bid(a):'开骰';
 const svg=(d,n=17)=>`<svg width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
 const icons={reset:'M3 11a9 9 0 1 1 3 8M3 4v7h7',down:'M4 15v5h16v-5M12 3v13m-5-5 5 5 5-5',next:'M5 12h14m-6-6 6 6-6 6',flip:'M3 7h16l-4-4m6 14H5l4 4',
   move:'M4 5h5v5H4zM15 14h5v5h-5zM7 14v3h4M13 7h4v3',style:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
   edit:'M8 3h8M10 3v6L4 19q-1 2 1 2h14q2 0 1-2L14 9V3M7 14h10'};
 const pip=['','5','37','357','1379','13579','134679'];
 const die=(f,cls='')=>`<span class="ln-die ln-f${f} ${cls}" role="img" aria-label="${f} 点">${[...pip[f]].map(v=>`<i style="grid-area:${Math.ceil(v/3)}/${(v-1)%3+1}"></i>`).join('')}</span>`;
 const btn=(id,txt,cl='',attr='')=>`<button type="button" data-ln="${id}" class="${cl}" ${attr}>${txt}</button>`;
 const pick=(key,name,list,value=s[key])=>`<select data-field="${key}" aria-label="${name}">${list.map(([v,l])=>`<option value="${v}" ${v===value?'selected':''}>${l}</option>`).join('')}</select>`;
 const chooseModel=(k='m')=>pick(k,k==='m'?'策略模型':'对照模型',models.map(m=>[m.id,m.label]));
 const key=k=>`<b class="ln-key ln-${k}">${k}</b>`;
 const bars=(v,k='A')=>`<div class="ln-bar ln-${k}"><i style="width:${100*v}%"></i></div>`;
 const assertHand=h=>Array.isArray(h)&&h.length===5&&h.every(x=>Number.isInteger(x)&&x>=1&&x<=6);
 const assertHistory=h=>Array.isArray(h)&&h.every((a,i)=>Number.isInteger(a)&&a>(i?h[i-1]:12)&&a<=60);
 const options=(i,h=s.h)=>{
   const lo=i?h[i-1]+1:13,hi=i<h.length-1?h[i+1]-1:60;
   return by(hi-lo+1).map(j=>[lo+j,bid(lo+j)]);
 };
 function alternate(i){
   s.idx=i;
   const ids=options(i).map(row=>row[0]);
   s.alt=ids.find(v=>v>s.h[i])??ids.findLast(v=>v<s.h[i])??s.h[i];
 }
 function setPosition(initial){
   if(!initial)return;
   if(initial.sample){
     s={...defaults(),face:s.face,f:s.f,k:s.k,i:s.i,m:model(initial.model)?initial.model:'full-17'};
     return;
   }
   if(model(initial.model))s.m=initial.model;
   if(['style','move','edit'].includes(initial.tab))s.tab=initial.tab;
   if(!assertHand(initial.hand)||!assertHistory(initial.history))return;
   const h=initial.history.slice();
   s={...s,tab:'move',source:'replay',hand:initial.hand.slice(),h,other:s.m==='full-29'?'full-17':'full-29'};
   const index=h.findIndex((a,i)=>options(i,h).length>1);
   s.compare=index===-1?'model':'bid';s.idx=-1;
   if(index!==-1)alternate(index);
 }
 function refresh(message=''){
   const scroll=$('.ln-timeline')?.scrollTop;
   const focus=document.activeElement,field=focus?.dataset.field,cmd=focus?.dataset.ln;
   root.querySelectorAll('details[id]').forEach(d=>d.open?opened.add(d.id):opened.delete(d.id));
   const tabs=[['move','看下一步'],['style','开局偏好'],['edit','规则试验']];
   const body=({move:movePage,style:stylePage,edit:editPage})[s.tab]();
   root.innerHTML=`<div class="ln-top"><h1>策略观察台</h1>
     <div class="ln-tabs" role="group" aria-label="观察视角">${tabs.map(([id,name])=>btn('tab:'+id,svg(icons[id])+name,'',`aria-pressed="${s.tab===id}"`)).join('')}</div>
     <div class="ln-utils">${btn('reset',svg(icons.reset)+'重置')}${btn('data',svg(icons.down)+'导出数据')}</div></div>
     ${body}<div class="visually-hidden" role="status" data-live></div>`;
   root.querySelectorAll('details[id]').forEach(d=>{d.open=opened.has(d.id)});
   if(scroll&&$('.ln-timeline'))$('.ln-timeline').scrollTop=scroll;
   if(field||cmd)$(field?'[data-field="'+field+'"]':'[data-ln="'+cmd+'"]')?.focus({preventScroll:true});
   $('[data-live]').textContent=message||$('.ln-reading')?.textContent||'';
   if(s.tab==='move')mountNextMoves();
 }
 function mountNextMoves(){
   // Use the very same inputs as the two probability columns. A previous
   // estimate may finish after an edit, so every render gets fresh targets.
   for(const group of ['A','B']){
     const el=$('.ln-next-slot[data-group="'+group+'"]');
     const {model,hand,history,legal,probs}=exportData[group];
     if(window.NextMove?.mount){
       window.NextMove.mount(el,{model,hand:hand.slice(),history:history.slice(),context:'lens',group});
     }else{
       const best=legal.reduce((x,y)=>probs[x]>=probs[y]?x:y);
       el.innerHTML=`<div class="ln-simple">${key(group)} 模型最常选 <strong>${action(best)}</strong>（${P(probs[best])}）</div>`;
     }
   }
 }
 function matchingDice(path){
   if(!path.length)return '首叫数量至少为 3。起初 1 点可以代替其他点数。';
   const last=path.at(-1),face=dieFace(last),match=Dice.count([s.hand],path);
   const need=Math.ceil(last/6)-match;
   const wild=Dice.isWild(path)?'1 可当 '+face:'1 只算 1';
   const tail=need>5?'对手只有 5 颗，叫法不成立':need>0?'还需对手有 '+need+' 颗匹配':'手牌已足够，叫法成立';
   return wild+'。手里有 '+match+' 颗符合 '+face+' 点，'+tail+'。';
 }
 function controls(alt){
   const h=s.h;
   const source=s.source==='replay'?'复盘带入了这一步能看到的手牌和叫法。修改不影响原局。':
     s.source==='opening'?'从开局偏好带入当前手牌。更换模型或点数，查看首叫如何变化。':
     '示例取自「本局全部叫骰 · 17」自战第 1,118 和 1,219 局。';
   const byModel=s.compare==='model';
   const matchA=matchingDice(h),matchB=matchingDice(alt);
   const matching=matchA===matchB?`<p>${matchA}</p>`:`<p>${key('A')} ${matchA}</p><p>${key('B')} ${matchB}</p>`;
   const differentLimits=!byModel&&s.idx===h.length-1&&s.alt!==h[s.idx]&&(s.alt===60||h.at(-1)===60);
   const choices=differentLimits?(s.alt===60?'B':'A')+' 组只能开骰':h.at(-1)===60?'只能开骰':h.length?'开骰或继续叫':'至少 3 个起叫';
   const modes=s.idx<0?'':`<div class="ln-modes" role="group" aria-label="对比方式">${['bid','model'].map((k,i)=>btn(k===s.compare?'stay':'mode',i?'换模型对比':'换叫法对比','','aria-pressed="'+(s.compare===k)+'"')).join('')}</div>`;
   const lines=h.map((v,i)=>{
      const selected=s.compare==='bid'&&i===s.idx;
      const who=(h.length-i)%2?'对手':'模型';
      if(!selected)return btn('index:'+i,`<i>${i+1}</i>${who}<strong>${action(v)} ${die(dieFace(v))}</strong>${options(i).length>1?'<small>对比这一步</small>':''}`,
        'ln-event',options(i).length>1?'':'disabled');
      return `<div class="ln-event ln-dual"><i>${i+1}</i>${who}<div>
      <label>${key('A')}${pick('a','A 组第 '+(i+1)+' 步的叫法',options(i),v)}</label>
      <label>${key('B')}${pick('b','B 组第 '+(i+1)+' 步的叫法',options(i),s.alt)}</label>
      </div></div>`;
   }).join('');
   return `<section class="ln-panel ln-controls">
     <div class="ln-flex"><h2>设置对局</h2>${s.source!=='sample'?btn('sample','返回示例','ln-link'):'<small>双人简版</small>'}</div>
     ${modes}
     <p class="ln-note">${byModel?'手牌与叫法相同，比较两个模型的选择。':'只改一步叫法，看模型会不会改变选择。'}</p>
     <div class="ln-field"><label>${byModel?key('A')+' 模型':'两组共用模型'}</label>${chooseModel()}</div>
     ${byModel?'<div class="ln-field"><label>'+key('B')+' 模型</label>'+chooseModel('other')+'</div>':''}
     <div class="ln-hand"><div class="ln-flex"><b>模型手牌 · ${h.length%2?'后手':'先手'}</b><small>点骰子换点数</small></div>
     <div class="ln-dice">${s.hand.map((v,i)=>btn('die:'+i,die(v),'ln-hand-die',`aria-label="第 ${i+1} 颗骰子，当前 ${v} 点，点击加一点"`)).join('')}</div></div>
     <div class="ln-flex"><h3>此前的叫骰记录</h3><small>${byModel?'两组相同':'正在对比第 '+(s.idx+1)+' 步'}</small></div>
     <div class="ln-timeline" tabindex="0" aria-label="按顺序排列的叫骰记录">${lines||'<p>还没有人叫骰。这是开局第一手。</p>'}
     <div class="ln-event ln-last"><i>${h.length+1}</i>轮到模型<span>${choices}</span></div></div>
     <div class="ln-match"><b>${h.length?'对手的叫法怎样才成立？':'开局如何叫骰？'}</b>${matching}</div>
     <p class="ln-source">${source}</p>
     ${btn('jump','查看两组的下一步'+svg(icons.next),'ln-link ln-jump')}
   </section>`;
 }
 function movePage(){
   const h=s.h, modelMode=s.compare==='model', alt=h.slice(), b=modelMode?s.other:s.m;
   if(!modelMode)alt[s.idx]=s.alt;
   const predict=(m,path)=>Dice.infer(m,s.hand,path,path.length%2);
   const aOut=predict(s.m,h), bOut=predict(b,alt), a=aOut.probs, c=bOut.probs;
   const aLegal=Dice.legal(h),bLegal=Dice.legal(alt);
   const ids=[...new Set([...aLegal,...bLegal])].sort((x,y)=>Math.max(a[y],c[y])-Math.max(a[x],c[x]));
   const target=h.length?0:ids[0], others=ids.filter(j=>j!==target);
   const diff=100*(c[target]-a[target]);
   const legal=(k,j)=>k==='A'?aLegal.includes(j):bLegal.includes(j);
   const pair=(p,q)=>`<div class="ln-pair">${bars(p)}${bars(q,'B')}</div>`;
   const num=(v,k)=>`<strong class="ln-${k}">${v}</strong>`;
   const row=(title,p,q,ok=true,ok2=true)=>`<div class="ln-dist"><span>${title}</span>${pair(p,q)}${num(ok?P(p):'不可选','A')}${num(ok2?P(q):'不可选','B')}</div>`;
   const draw=j=>row(action(j)+(j?' '+die(dieFace(j)):''),a[j],c[j],legal('A',j),legal('B',j));
   const other=others.slice(3),sum=p=>other.reduce((v,j)=>v+p[j],0);
   const leads=[target,...others.slice(0,3)];
   const totalMove=ids.reduce((s,j)=>s+Math.abs(a[j]-c[j]),0)/2;
   const same=(s.m===b&&h.every((v,i)=>v===alt[i]));
   const modeNote=same?'两组输入相同。更换一组的模型或叫法，可以观察概率变化。':
     Dice.isWild(h)!==Dice.isWild(alt)?'两组的万能状态不同。叫过 1 后，1 仅代表自己。':
     ids.length===1?'已经叫到 10 个 6，只能开骰。':!h.length?'开局至少叫 3 个。上方比较的是两组中选择概率最高的叫法。':
     aLegal.length!==bLegal.length?'上一步的叫法不同，两组能选的动作也不同。表中列出两组所有可选动作。':
     totalMove<1e-7?'两组的动作分布相同。即使只看最近 1 次或 2 次叫骰，模型仍知道 1 是否万能。':
     '模型按这些概率选择下一步，偶尔也会选较少见的动作。';
   const caption=modelMode?[label(s.m),label(s.other)]:[action(h[s.idx]),action(s.alt)];
   exportData={kind:'decision',action_encoding:'0 = 开骰，1–60 = 6 × (数量 − 1) + 点数。3 个起叫。',seat:h.length%2,A:{model:s.m,hand:s.hand,history:h,legal:aLegal,...aOut},
     B:{model:b,hand:s.hand,history:alt,legal:bLegal,...bOut},target,delta_percentage_points:diff};
   const lastDiff=!modelMode&&s.idx===h.length-1;
   const recent=!h.length?'模型先叫':lastDiff?'轮到模型':'对手刚'+action(h.at(-1));
   const compare=modelMode?'对比模型':(s.idx===0?'对比首叫':'对比第 '+(s.idx+1)+' 步的叫法');
   const focused=action(target);
   const nextHeader=`<div class="ln-flex"><h2>下一步怎么走</h2><small>第 ${h.length+1} 步 · ${recent}</small></div>
     <div class="ln-focus">${compare}<span class="ln-A">A　${caption[0]}</span><span class="ln-B">B　${caption[1]}</span></div>`;
   const rows=modelMode?'':modelTable(h,alt);
   return `<div class="ln-work">
    <section class="ln-panel ln-next" tabindex="-1">${nextHeader}
     <div class="ln-next-pair">${['A','B'].map(group=>`<div class="ln-next-slot" data-group="${group}" role="group" aria-label="${group} 组，${caption[group==='A'?0:1]}"></div>`).join('')}</div>
    </section>
    ${controls(alt)}
    <section class="ln-panel ln-chart">
     <div class="ln-flex"><h2>模型选择各动作的概率</h2><small>表示选择频率，与胜率不同</small></div>
     <div class="ln-reading">
       <div><span>${key('A')}选择${focused}</span>${num(P(a[target]),'A')}</div>
       <div><span>${key('B')}选择${focused}</span>${num(P(c[target]),'B')}</div>
       <div><span>差值 · B − A</span><strong>${sign(diff)} <small>百分点</small></strong></div>
     </div>
     <div class="ln-dist ln-label"><span>下一步</span><div><span>0</span><span>50%</span><span>100%</span></div><span class="ln-A">A 组</span><span class="ln-B">B 组</span></div>
     ${leads.map(draw).join('')}${other.length?row('其余 '+other.length+' 种',sum(a),sum(c)):''}
     <p class="ln-source">${modeNote}</p>
     <details id="ln-all"><summary>查看全部 ${ids.length} 个动作</summary><div class="ln-scroll">${ids.sort((u,v)=>u-v).map(draw).join('')}</div></details>
    </section>
   </div>${rows}`;
 }
 function modelTable(h,alt){
   const chosen=['full-17','full-29','full-43','two-17','last-17'];
   const order=chosen.includes(s.m)?chosen:[s.m,...chosen];
   exportData.call_by_model=[];
   const rows=order.map(id=>{
      const x=Dice.infer(id,s.hand,h,h.length%2).probs[0],y=Dice.infer(id,s.hand,alt,h.length%2).probs[0];
      exportData.call_by_model.push({model:id,A:x,B:y,delta_percentage_points:100*(y-x)});
      return btn('model:'+id,`<b>${label(id)}</b><span>${P(x)}</span><div class="ln-slope" style="--l:${100*Math.min(x,y)}%;--w:${100*Math.abs(x-y)}%"><i></i><b style="left:${x*100}%"></b><b style="left:${y*100}%"></b></div><span>${P(y)}</span><strong>${sign(100*(y-x))}</strong>`,'ln-comprow',`aria-pressed="${s.m===id}"`);
   }).join('');
   return `<section class="ln-panel ln-second"><div class="ln-flex"><h2>不同模型选择开骰的概率</h2><small>点一行切换模型 · 差值单位为百分点</small></div>
   <div class="ln-comprow ln-label"><span>策略版本</span><span class="ln-A">A 开骰</span><div><span>0</span><span>50%</span><span>100%</span></div><span class="ln-B">B 开骰</span><span>差值 B − A</span></div>${rows}
   <p class="ln-source">17、29、43 代表不同训练种子。固定手牌和其他叫法，只比较第 ${h.length+1} 步模型选择开骰的概率。</p></section>`;
 }

 function stylePage(){
   const rows=['full-17-s100','full-17-s400','full-17-s1200','full-17','full-29','full-43','two-17','two-29','two-43','last-17','last-29','last-43'];
   const headings=['第 100 步','第 400 步','第 1,200 步','第 3,000 步'];
   const d=D.open[s.m],top=Dice.legal([]).sort((a,b)=>d.p[b]-d.p[a]),f=s.face;
   const matrix=rows.map((id,i)=>{
     const dist=D.open[id].p,vs=[...dist.slice(13,19),dist.slice(19).reduce((a,b)=>a+b,0)];
     const line=vs.map((v,j)=>{
       const text=j===6?'4 个及以上':bid(j+13);
       return `<span class="ln-tile" title="${text} · ${P(v)}" style="background:rgba(40,90,201,${.047+v*.953});color:${v>.66?'white':'#10284a'}">${v<.0005?'＜0.1':(100*v).toFixed(1)}</span>`;
     }).join('');
     return (i===0?'<h3>本局全部叫骰 · 种子 17 的训练快照</h3>':i===4?'<h3>其余模型 · 第 3,000 步</h3>':'')+
       btn('model:'+id,`<strong>${headings[i]||label(id)}</strong>${line}`,'ln-heat',`aria-pressed="${id===s.m}"`);
   }).join('');
   const groups=d.byFace[f-1];
   exportData={kind:'opening',p_index:'6 × (数量 − 1) + 点数',byFace_index:'行 0–5 对应点数 1–6，列 0–5 对应匹配数，值为该组叫 3 个该点数的概率',selected_model:s.m,selected_face:f,models,open:D.open,ordered_throws_by_face:D.groupN};
   return `<div class="ln-grid ln-opening"><section class="ln-panel">
    <div class="ln-flex"><h2>首叫分布</h2><small>越深越常叫 · 单位 %</small></div>
    <div class="ln-heat ln-head"><span>选择一行</span>${by(6).map(i=>`<span>3 × ${die(i+1)}</span>`).join('')}<span>≥ 4 个</span></div>
    ${matrix}
    <p class="ln-source">按 252 种无序手牌的投出概率加权。每行合计约 100%。快照仅覆盖四个时点，无法确定中途何时改变。</p>
   </section>
   <section class="ln-panel ln-profile">
    <div class="ln-flex"><h2>开局偏好</h2>${chooseModel()}</div>
    <p class="ln-note">训练 ${N(model(s.m).episodes)} 局后，模型最常这样开局</p>
    <div class="ln-best"><strong>${action(top[0])} ${die(dieFace(top[0]))}</strong><b>${P(d.p[top[0]])}</b></div>
    <h3>手牌会怎样影响首叫？</h3>
    <div class="ln-face">${by(6).map(i=>btn('face:'+(i+1),die(i+1),'',`aria-pressed="${i+1===f}" aria-label="分析三个 ${i+1}"`)).join('')}</div>
    <p class="ln-note">选一个点数，查看模型叫 3 个 ${f} 的概率。匹配数${f===1?'只计 1':'合计 1 和 '+f+' 的颗数'}。</p>
    <div class="ln-group ln-label"><span>匹配</span><span>选择概率</span><span>投法数</span></div>
    ${groups.map((p,i)=>`<div class="ln-group"><span>${i} 颗</span>${bars(p)}<b>${P(p)}</b><small>${N(D.groupN[f-1][i])}</small></div>`).join('')}
    <p class="ln-source">枚举五骰共 7,776 种等可能投法。各组只统计当前选中的叫法。</p>
    <details id="ln-top"><summary>查看最常用的五种开局</summary>${top.slice(0,5).map(j=>`<div class="ln-group"><span>${action(j)}</span>${bars(d.p[j])}<b>${P(d.p[j])}</b></div>`).join('')}</details>
    <div class="ln-open-now">${btn('opening','看模型拿到这手牌会怎么叫'+svg(icons.next,15),'ln-link')}<div class="ln-mini-hand">${s.hand.map(v=>die(v)).join('')}</div></div>
   </section></div>`;
 }
 const unpack=txt=>Uint8Array.from(atob(txt),c=>c.charCodeAt(0));
 function inspect(i,r){
   const opening=records[r][i*2],before=records[r][i*2+1],f=dieFace(opening);
   let mine=0,total=0;
   for(let j=0;j<10;j++){
     const v=hands[10*i+j];
     if(v===f||v===1){total++;if(j>=5)mine++}
   }
   const hit=opening>=13&&opening<=18&&(!s.f||s.f===f)&&mine<=s.k;
   return {opening,before,hit,total,mine,after:hit?Number(total<3):before};
 }
 function trial(){
   if(!hands){hands=unpack(T.hands);records=T.rivals.map(r=>unpack(r.rows))}
   const id=3*s.f+s.k;
   if(cache.has(id))return cache.get(id);
   const rows=records.map((_,j)=>{
     let before=0,plus=0,minus=0,hits=0;
     for(let i=0;i<T.n;i++){
       const x=inspect(i,j);
       before+=x.before;plus+=+(x.after>x.before);minus+=+(x.after<x.before);hits+=+x.hit;
     }
     const net=plus-minus,diff=net/T.n,err=1.96*Math.sqrt(Math.max(0,((plus+minus)/T.n-diff*diff)/(T.n-1)));
     return {opponent:T.rivals[j].name,before:before/T.n,after:(before+net)/T.n,diff,net,err,hits,plus,minus};
   });
   cache.set(id,rows);return rows;
 }
 const policy=()=>({format:'dicelab.open.v1',base:'full-17',face:s.f,at_most:s.k});
 function editPage(){
   const rows=trial(), custom=!!(s.f||s.k), range=Math.max(.5,...rows.map(r=>Math.ceil((Math.abs(r.diff)+r.err)*100)));
   exportData={kind:'paired_rule_test',rule:policy(),n_per_opponent:T.n,seed:T.seed,unit:'before、after、diff、err 为比例，其中 err 为配对差值 95% 正态近似区间半宽。',rows};
   const differences=rows.map(r=>{
     const center=50+5000*r.diff/range,width=5000*r.err/range;
     const tone=r.diff>0?'ln-up':r.diff<0?'ln-down':'';
     return `<div class="ln-result ${tone}"><div class="ln-flex"><b>${label(r.opponent)}</b><span>${P(r.before)} → ${P(r.after)}</span><strong>${sign(100*r.diff)}<small> 个百分点</small></strong></div>
     <div class="ln-interval"><i style="left:${center-width}%;width:${2*width}%"></i><b style="left:${center}%"></b></div>
     <div class="ln-flex ln-numbers"><span>触发 ${N(r.hits)}　输转赢 ${N(r.plus)}　赢转输 ${N(r.minus)}</span><span>净增 ${sign(r.net,0)} 场</span></div>
     <p class="ln-note">约 95% 区间　[${sign(100*(r.diff-r.err))}, ${sign(100*(r.diff+r.err))}] 个百分点</p></div>`;
   }).join('');
   const i=s.i, hand=j=>`<div class="ln-case-hand">${j?'后手':'先手'} ${Array.from(hands.slice(10*i+j*5,10*i+j*5+5),v=>die(v)).join('')}</div>`;
   exportData.example={number:i+1,first:Array.from(hands.slice(10*i,10*i+5)),second:Array.from(hands.slice(10*i+5,10*i+10)),
      results:records.map((_,r)=>({opponent:T.rivals[r].name,...inspect(i,r)}))};
   const cases=records.map((_,r)=>{
     const x=inspect(i,r),delta=x.after-x.before;
     const result=delta>0?'输变赢':delta<0?'赢变输':x.before?'仍然赢':'仍然输';
     return `<div class="ln-case-row"><b>${model(T.rivals[r].name).seed} 号</b><span>${action(x.opening)}</span><span>${x.hit?'开骰，共有 '+x.total+' 个 '+dieFace(x.opening):'按原策略出招'}</span><b class="${delta>0?'ln-up':delta<0?'ln-down':''}">${result}</b></div>`;
   }).join('');
   return `<div class="ln-grid ln-edit">
     <section class="ln-panel"><div class="ln-flex"><h2>何时直接开骰？</h2>${btn('defaults','恢复默认规则','ln-link')}</div>
      <p class="ln-note">让「本局全部叫骰 · 17」当后手，第一次轮到它时试用新规则。修改条件后，自动重算对三位对手的胜率。</p>
      <div class="ln-field"><label>对方叫的点数</label>${pick('f','首叫点数',[[0,'任意点数'],...by(6).map(i=>[i+1,(i+1)+' 点'])])}</div>
      <div class="ln-field"><label>手中匹配数</label>${pick('k','匹配数上限',by(3).map(i=>[i,'至多 '+i+' 颗']))}</div>
      <div class="ln-rule"><b>对手首叫 3 个${s.f?' '+s.f:''}，手中${s.k?'最多匹配 '+s.k+' 颗':'没有匹配的骰子'}时，立即开骰。</b>
       <p>${s.f===1?'只统计手中的 1':s.f?'合计手中的 1 和 '+s.f:'叫 1 时只计 1，叫其他点数时加上手里的 1'}。其他情况照原策略行动。</p></div>
      <div class="ln-buttons">${btn('load','导入规则')}${btn('save',svg(icons.down)+'导出规则','ln-primary')}</div>
      <input type="file" accept="application/json,.json" id="ln-upload" hidden>
      <p class="ln-source" id="ln-msg" role="status">仅接受本页格式的 JSON，文件留在本机。</p></section>
     <section class="ln-panel"><div class="ln-flex"><h2>后手胜率变化</h2><small>原策略 → 加规则后</small></div>
      <p class="ln-note">每组共 ${N(T.n)} 局，复用同一批骰子。圆点为胜率差，横线为配对差值的区间。</p>
      <div class="ln-flex ln-axis"><span>−${range} 个百分点</span><span>0</span><span>+${range} 个百分点</span></div>
      ${differences}
      <p class="ln-source">${custom?'当前结果用于探索。继续筛选后，应另用新骰局评估。':'默认规则从 '+N(T.development)+' 局开发对战中选出，这里使用新骰局评估。'}</p></section></div>
     <section class="ln-panel ln-second">
      <div class="ln-flex"><h2>第 ${N(i+1)} 副 · 后手视角</h2><div class="ln-actions">
       ${btn('demo:552','第 553 副',i===552?'ln-active':'')}${btn('demo:293','第 294 副',i===293?'ln-active':'')}${btn('forward','下一副胜负改变的牌'+svg(icons.next,15))}</div></div>
      <div class="ln-cases"><div>${hand(0)}${hand(1)}</div>
      <div><div class="ln-case-row ln-label"><span>先手</span><span>首叫</span><span>后手怎么选</span><span>胜负</span></div>${cases}</div></div>
      <p class="ln-source" id="ln-note">${[552,293].includes(i)?'第 553 副和第 294 副的后手拿到相同的手牌，先手骰子不同。':''}案例从归档逐局重算，局后才展示两盅骰子。</p>
      <details id="ln-method"><summary>计算方法与适用范围</summary><p>开骰立刻结算，可按实际骰面判定。改叫其他数量或点数需要另行模拟。7 种点数条件与 3 档门槛共 21 条规则。每副牌的配对差为新胜负减旧胜负，区间为差的均值加减 1.96 个标准误。未校正多重比较，未覆盖训练种子差异。</p></details>
     </section>`;
 }
 function save(name,obj){
   const a=document.createElement('a');
   a.href=URL.createObjectURL(new Blob([JSON.stringify(obj,null,2)],{type:'application/json'}));
   a.download=name+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),4000);
 }
 async function importRule(input){
   const file=input.files[0];input.value='';if(!file)return;
   try{
     if(file.size>4096)throw Error();
     const x=JSON.parse(await file.text());
     if(!input.isConnected)return;
     if(x?.format!=='dicelab.open.v1'||x.base!=='full-17'||Object.keys(x).length!==4||!by(7).includes(x.face)||!by(3).includes(x.at_most))throw Error();
     s.f=x.face;s.k=x.at_most;refresh();
     $('#ln-msg').textContent='已导入规则，三组结果已更新。';
   }catch{
     if(input.isConnected)$('#ln-msg').textContent='文件格式不符。请使用本页导出的规则 JSON。';
   }
 }
 function change(e){
   if(e.target.closest('.ln-next-slot'))return;
   if(e.target.id==='ln-upload')return importRule(e.target);
   const k=e.target.dataset.field,v=e.target.value;
   if(k==='a')s.h[s.idx]=Number(v);
   else if(k==='b')s.alt=Number(v);
   else if(['m','other'].includes(k))s[k]=v;
   else if(['f','k'].includes(k))s[k]=Number(v);
   else return;
   refresh();
 }
 function click(e){
   if(e.target.closest('.ln-next-slot'))return;
   const target=e.target.closest('[data-ln]');if(!target||target.disabled)return;
   const [cmd,val]=target.dataset.ln.split(':');
   switch(cmd){
    case 'tab':s.tab=val;break;
    case 'reset':s={...defaults(),tab:s.tab};opened.clear();root.querySelectorAll('details[open]').forEach(d=>d.open=false);break;
    case 'sample':s={...defaults(),face:s.face,f:s.f,k:s.k,i:s.i};break;
    case 'opening':
      setPosition({model:s.m,history:[],hand:s.hand});
      s.source='opening';root.scrollIntoView({block:'start'});break;
    case 'index':alternate(+val);s.compare='bid';break;
    case 'mode':s.compare=s.compare==='bid'?'model':'bid';break;
    case 'jump':$('.ln-next').focus({preventScroll:true});$('.ln-next').scrollIntoView({block:'start'});return;
    case 'die':s.hand[+val]=s.hand[+val]%6+1;break;
    case 'model':s.m=val;break;
    case 'face':s.face=+val;break;
    case 'demo':s.i=+val;break;
    case 'defaults':s.f=s.k=0;s.i=552;break;
    case 'save':save('DiceLab-rule-'+s.f+'-'+s.k,policy());return;
    case 'load':$('#ln-upload').click();return;
    case 'data':save('DiceLab-'+s.tab,exportData);return;
    case 'forward':
      for(let n=1;n<=T.n;n++){
        const i=(s.i+n)%T.n;
        if(records.some((_,r)=>{const x=inspect(i,r);return x.before!==x.after})){
          s.i=i;refresh('第 '+(i+1)+' 副');return;
        }
      }
      $('#ln-note').textContent='这条规则未改变本批牌局的胜负。';return;
    default:return;
   }
   refresh();
   if(cmd==='model'&&(s.tab==='move'||innerWidth<=930))$(s.tab==='move'?'.ln-next':'.ln-profile').scrollIntoView({block:'start'});
 }
 function render({app,lab,initial}){
   models=lab.models;
   D=window.LensData;
   if(!D?.trial||!D.open){app.textContent='观察台缺少开局统计或配对记录，请使用完整离线页面。';return}
   T=D.trial;
   setPosition(initial);
   root=document.createElement('div');root.className='lens';
   root.addEventListener('click',click);
   root.addEventListener('change',change);
   app.replaceChildren(root);
   refresh();
 }
 return Object.freeze({render});
})();

