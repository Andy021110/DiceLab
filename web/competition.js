// Advanced tools are optional. This offline page never runs supplied Python code.
(()=>{
 'use strict';
 const manual=document.currentScript?.src?'../MCP.html':'MCP.html';
 const esc=v=>String(v).replace(/[&<>"']/g,s=>'&#'+s.charCodeAt(0)+';');
 const header=(title,ctx)=>`<div class="pr-header"><div><a href="#arena">${ctx.icon('prev',15)}我的打法</a><h1>${title}</h1></div><a href="#play">回牌桌</a></div>`;
 function connect(node,c){
   const {events,examples}=window.DiceTracks;
   const id=location.hash.split('/')[1];
   let active=events.find(t=>t.id===id)||events[0];
   const rot=(label,txt,link)=>`<a href="#${link}"><b>${label}</b><span>${txt} ${c.icon('next',14)}</span></a>`;
   node.classList.add('trk');
   node.innerHTML=header('让 AI 参赛',c)+`
     <p class="trk-intro">选一条赛道，复制指令，发给你的 AI 助手。第一次玩可以直接选第一项。</p>
     <div class="trk-main">
       <section class="trk-menu" aria-label="选择赛道">
         ${['实战赛','研究赛'].map((group,g)=>`
         <div class="trk-group">
            <h2>${c.icon(g?'flask':'play',18)}${group}<small>${g?'先试验，定稿后再比':'第一局就算分'}</small></h2>
            ${events.slice(g*2,g*2+2).map((t,j)=>`
            <button type="button" data-track="${t.id}" aria-pressed="false" aria-label="${t.title}">
              <span class="trk-num">0${g*2+j+1}</span>
              <span><b>${t.title.split(' · ')[1]}</b><small>${['每局从头开始','根据过去几局调整','改一条叫骰规则','改一条学习规则'][g*2+j]}</small></span>
              <i>${c.icon('check',15)}</i>
            </button>`).join('')}
         </div>`).join('')}
       </section>
       <section class="trk-paper">
         <div class="trk-paper-top"><span>发给 AI 的指令</span><span data-count></span></div>
         <h2 data-title></h2>
         <p data-summary></p>
         <label><textarea readonly aria-label="参赛指令" rows="5" spellcheck="false"></textarea></label>
         <button type="button" data-copy class="pr-main"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M4 16a2 2 0 0 1-1-2V5a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2"/></svg>复制这条指令</button>
         <div class="cp-msg" role="status"></div>
         <p class="trk-note">发给普通聊天助手可以学一手。连接 DiceLab 后才能跑真实对局。复制不会自动发送、扣费或报名。</p>
       </section>
     </div>
     <div class="trk-study"><a href="#benchmark">专项陪练 · 每版 64 至 16,384 局 ${c.icon('arrow',15)}</a><a href="${manual}" target="_blank" rel="noopener">MCP 开发者手册 ${c.icon('book',16)}</a></div>
     <details class="trk-show"><summary>${c.icon('replay',18)}<b>看试赛示例</b><span data-teaser></span>${c.icon('down',16)}</summary><div data-example></div></details>
     <details class="pr-math trk-help"><summary>怎样让 AI 真正跑起来？</summary>
       <ol class="cp-how">
         <li><b>下载并解压完整项目。</b>在 Mac 上双击「检查 AI 接入.command」，按指南连接支持本机 MCP 的 AI 助手。首次配置可能要下载依赖。</li>
         <li><b>发出上面的指令。</b>助手应能说出项目名和剩余局数。确认打法后，裁判在本机完成对局。这里不能直接检测助手是否连接。</li>
         <li><b>看真实战绩。</b>让助手给出实验编号、胜场和一局叫骰记录。到「实验室 → 自主研究」导入项目的 report.json 可看更多细节。文件里有你的源码，请妥善保管。</li>
       </ol>
       <p>每个项目最多 100 万局。局数和外部 AI 的服务费分开计算。项目已锁定时请换新项目。任务中断时，用原版本、对手、批次和局数续跑。</p>
       <p>研究赛练习分数不进入盲赛。只有你同意后才可定稿，主持人按「赛道分组.md」另开同组比赛。边打边学的程序在定稿后仍按原规则更新记忆。</p>
       <div class="pr-more"><a href="#research">自主研究</a><a href="#season">本机联赛</a><a href="#coaches">认识教练</a></div>
     </details>
     <div class="trk-more">${rot('还没学过叫骰？','教我玩一局','coach')}${rot('暂时没连接助手？','直接试打 100 局','arena')}${rot('想看哪些 AI 更强？','看全员循环赛','rounds')}</div>`;
   const q=s=>node.querySelector(s);
   const input=q('textarea'),status=q('.cp-msg'),buttons=node.querySelectorAll('[data-track]');
   let request=0;
   function fit(){
     input.style.height='auto';
     input.style.height=(input.scrollHeight+3)+'px';
   }
   const resize=new ResizeObserver(fit);
   resize.observe(node);
   window.addEventListener('hashchange',()=>resize.disconnect(),{once:true});
   function show(t){
     ++request;
     active=t;
     status.textContent='';
     for(const b of buttons)b.setAttribute('aria-pressed',String(t.id===b.dataset.track));
     q('[data-title]').textContent=t.title;
     q('[data-count]').textContent=t.versions===1?'试赛 100 局':'试赛 2 版 × 100 局';
     q('[data-summary]').textContent=t.summary;
     input.value=t.prompt;fit();
     const demo=examples[t.id],r=demo[0];
     q('[data-teaser]').textContent=t.versions===1?
       `前 50 局赢 ${r.firstHalf} 局，后 50 局赢 ${r.secondHalf} 局`:
       `两版各赢 ${r.wins} 局和 ${demo[1].wins} 局`;
     q('[data-example]').innerHTML=`<p>这是内置示例的实测记录。陪练从第 51 局起换打法，每版用同一批骰子。你新跑的结果可能不同。</p>
       ${demo.map(row=>`<article><h3>第 ${row.version} 版 · ${esc(row.description)}<strong>赢 ${row.wins} / ${row.games} 局</strong></h3>
         <div class="trk-bars">${[row.firstHalf,row.secondHalf].map((x,i)=>`<div><span>${i?'后':'前'} 50 局</span><i><b style="width:${2*x}%"></b></i><b>${x} 胜</b></div>`).join('')}</div>
         <p><b>第 ${row.sample.game} 局</b>　${row.sample.actions.map(a=>esc(a.player+a.move)).join(' → ')}。${esc(row.sample.reason)}我方${row.sample.won?'赢':'输'}。</p>
       </article>`).join('')}
       <p>每版只有 100 局，前后差异可能来自运气、适应过程或对手的变化。</p>`;
   }
   for(const b of buttons)b.onclick=()=>{
     show(events.find(t=>t.id===b.dataset.track));
     try{history.replaceState(null,'','#connect/'+active.id);}catch{}
   };
   q('[data-copy]').onclick=async()=>{
     const turn=++request;
     try{
       await navigator.clipboard.writeText(active.prompt);
       if(turn===request)status.textContent='已复制。到 AI 助手里粘贴并发送。';
     }catch{
       if(turn!==request)return;
       input.focus();input.select();input.setSelectionRange(0,input.value.length);
       status.textContent='已选中指令，按 ⌘C 或 Ctrl+C 复制。手机上长按文字选择复制。';
     }
   };
   show(active);
 }
 function check(d){
   const need=ok=>{if(!ok)throw Error('这份文件不是完整的赛季成绩。请选联赛输出的 standings.json。');};
   const id=x=>typeof x==='string'&&/^[a-zA-Z0-9_-]{1,90}$/.test(x);
   const natural=x=>Number.isSafeInteger(x)&&x>=0;
   const hash=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
   need(d?.schema==='dicelab.league.1'&&typeof d.demo==='boolean'&&d.verified===true&&id(d.season)&&hash(d.commitment));
   const n=d.gamesPerOpponent;
   need(natural(n)&&n>0&&n%2===0&&Array.isArray(d.rows)&&d.rows.length>0&&d.rows.length<1000);
   const ids=new Set();
   for(const [i,row] of d.rows.entries()){
     need(id(row.project)&&!ids.has(row.project)&&row.rank===i+1&&hash(row.digest)&&natural(row.version));
     ids.add(row.project);
     need(!row.cardName||typeof row.cardName==='string'&&row.cardName.length<=80);
     need(Array.isArray(row.results)&&row.results.length===(d.previous&&d.previous!==row.project?3:2));
     let w=0,num=0;
     for(const r of row.results){
       need(typeof r.opponent==='string'&&r.opponent.length<150&&hash(r.hash)&&natural(r.wins)&&r.games===n&&r.wins<=n);
       if(r.kind==='hidden'){num++;w+=r.wins;}else need(r.kind==='champion');
       const e=r.example;need([0,1].includes(e?.seat)&&[0,1].includes(e.winner)&&Array.isArray(e.actions));
       const acts=e.actions;need(acts.length>=2&&acts.length<=49&&acts.at(-1)===0&&acts.slice(0,-1).every((a,j)=>natural(a)&&a<=60&&a>(j?acts[j-1]:12)));
     }
     need(num===2&&row.wins===w&&row.games===num*n&&(!i||d.rows[i-1].wins>=w));
   }
   need((d.previous===null||ids.has(d.previous))&&d.champion===d.rows[0].project);
   if(d.rows.some(row=>'track' in row)){
     const track=d.rows[0].track;
     const event=window.DiceTracks.events.find(t=>t.id===track&&t.scoring==='blind');
     need(event&&!d.previous&&!d.demo&&d.rows.every(row=>row.track===track&&row.mode===event.mode));
   }
   return d;
 }
 let imported=null,active=1;
 function board(node,c){
   const source=active===2?imported:window.LeagueDemos[active];
   const d=check(source);
   const event=window.DiceTracks.events.find(t=>t.id===d.rows[0].track);
   const label=row=>esc(row.cardName||row.project);
   const previous=d.rows.find(r=>r.project===d.previous);
   const style=r=>`${r.wins} 胜 / ${r.games} 局`;
   const m=(r,x)=>{
     const e=x.example,seq=e.actions.map((a,i)=>(i%2===e.seat?'本方':'对手')+NextMove.text(a)).join(' → ');
     return `<div class="cp-bout"><div><b>${x.kind==='champion'?'上届冠军 · '+label(previous):esc(x.opponent)}</b><strong>${style(x)}</strong></div>
       <p>首局　${seq}　·　本方${e.winner?'负':'胜'}</p></div>`;
   };
   node.innerHTML=header('赛季榜',c)+`<section class="pr-board">
    <div class="pr-board-head"><h2>${active===2?'导入成绩 · ':''}${event?event.title:d.demo?'本机演练':'本机联赛'}　${esc(d.season)}</h2>
      <button class="pr-minor" data-upload>导入成绩</button>
      <input type="file" accept=".json" hidden>
    </div>
    <div role="alert"></div>
    <div class="cp-tabs">${['演练第一季','演练第二季',...(imported?['本次导入']:[])].map((s,i)=>`<button data-season="${i}" aria-pressed="${i===active}">${s}</button>`).join('')}</div>
    <p>${d.demo?'下面是用已定稿策略实际打出的演练成绩，与你的练习分开。':''}每个打法对两位赛前未公开的对手各打 ${d.gamesPerOpponent} 局，按合计胜场排名。</p>
    <p>${event?'研究赛分组计分，不继承通用联赛冠军。':previous?'上届冠军是「'+label(previous)+'」。单独挑战冠军的成绩不计入排名。':'这是第一季，还没有上届冠军。'}${d.rows.length===1?'只有一个参赛版本，本季只能作为参照。':''}</p>
    ${d.rows.map((r,i)=>`<details class="cp-rank" ${i===0?'open':''}><summary>
     <span class="cp-place">${r.rank}</span><b>${label(r)}</b><strong>${style(r)}</strong>${c.icon('down',16)}</summary>
     <div>${r.results.map(x=>m(r,x)).join('')}</div></details>`).join('')}
     <p class="pr-local">${active===2?'本页只检查数据格式、叫法和计分。请用本机联赛工具复核原始对局。':'两季演练均已在本机重放核验。'}这是同一台电脑上的比赛，无法对持有本机文件的人保密。</p>
   </section>
    <section class="pr-connect"><h2>怎么让我的打法参赛？</h2><ol class="cp-how">
     <li>在「我的打法」完成试赛，点「保存打法」再点「定稿并下载」。</li>
     <li>在 Mac 解压后的 DiceLab 文件夹双击 <b>参加本机联赛.command</b>，输入 c 后按回车，选择刚下载的定稿。也可直接选已经定稿的研究项目。</li>
     <li>第一次参赛会额外验证 100 局。锁定版本后再安排对手。结束时会打开成绩单，也能在这里导入 standings.json。</li>
     </ol><div class="pr-actions"><a href="#arena" class="pr-main">回到我的打法</a><a href="#connect">让 AI 参赛</a></div></section>`;
   const input=node.querySelector('input');
   node.querySelectorAll('[data-season]').forEach(b=>b.onclick=()=>{active=Number(b.dataset.season);board(node,c);});
   node.querySelector('[data-upload]').onclick=()=>input.click();
   input.onchange=async()=>{
     try{
       const file=input.files[0];if(!file)return;
       if(file.size>4*1024*1024)throw Error('文件过大，请选联赛生成的成绩单。');
       const next=check(JSON.parse(await file.text()));imported=next;active=2;
       board(node,c);
     }catch(err){
       const alert=node.querySelector('[role=alert]');alert.className='pr-error';
       alert.textContent=err instanceof SyntaxError?'文件无法读取，请选联赛的成绩单。':err.message;
       input.value='';
     }
   };
 }
 function render(c){
   c.app.innerHTML='<div class="comp"></div>';
   const node=c.app.firstChild;
   if(location.hash==='#season')board(node,c);else connect(node,c);
 }
 window.Competition={render};
})();
