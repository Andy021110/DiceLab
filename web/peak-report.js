// This comparison uses a separate, paired evaluation. Never blend it into the
// archived 16-player all-play-all or the frozen first/second-generation study.
window.PeakReport=(()=>{
 'use strict';
 const f=x=>x.toFixed(2),pct=x=>f(x)+'%',sign=x=>(x>0?'+':'')+f(x);
 function render(icon){
   const d=PeakScores,g=d.adaptation.scenarios,base=d.field.all;
   const rate=(key,window)=>g[key][window]['coach-peak'].pct[0];
   const rows=[['原有 16 位',base],['新增 3 位',d.fresh.all],['历史复测 5 位',d.history.all]].map(([label,v])=>
    `<tr><th scope="row">${label}</th><td>${v.gamesPerPlayer.toLocaleString('zh-CN')}</td><td>${pct(v.before.pct)}</td><td>${pct(v.after.pct)}</td><td>${sign(v.gain.pct)}</td><td>${sign(v.gain.lo)} 至 ${sign(v.gain.hi)}</td></tr>`
   ).join('');
   const options=PerfectPractice.list.map(r=>{
     const x=d.ceilings.find(c=>c.threshold===r.p);
     return `<button type="button" data-ct-challenge="${r.id}"><span class="likeness guest-${r.face}"></span><span><b>${r.name}</b><small>最优胜率 ${pct(x.equal.pct)}</small></span>${icon('arrow',17)}</button>`;
   }).join('');
   const bars=[['换招后第 1–4 局','65-68'],['第 5–8 局','69-72'],['第 9–16 局','73-80'],['第 17–32 局','81-96'],['第 33–64 局','97-128']].map(([name,k])=>{
     const x=rate('switch',k);
     return `<div><span>${name}</span><i><em style="width:${x}%"></em></i><b>${pct(x)}</b></div>`;
   }).join('');
   return `<section class="pk-top">
     <div class="pk-master"><div class="pk-intro"><span class="likeness guest-1"></span><div><small>双人桌 · 大师</small><h2>应变</h2></div></div>
        <p>它会根据你怎么叫、什么时候开骰，随时调整下一局的打法。试试先大胆叫几局，再突然变保守。</p>
        <button data-ct-challenge="coach-peak">挑战新大师 ${icon('arrow',17)}</button>
     </div>
     <div class="pk-teach"><h2>跟着最优解打</h2><p>选一位打法固定的对手。轮到你时，看建议再决定叫多少或开骰。自己换招也能接着学。</p>
       <div>${options}</div>
       <p>数字按双方先后手各半、每步都按最优建议打计算。只知道对方的规则，看不到暗骰。</p>
     </div></section>
     <section class="cr-pane pk-report">
      <div class="cr-heading"><h2>新大师离最优解还有多远？</h2><button class="cr-dl" data-pk-dl>${icon('download',16)}下载这次成绩</button></div>
      <div class="pk-grid">
        <div><h3>一直对战灰狼</h3>
         <div class="pk-numbers"><div><small>旧大师</small><b>${pct(g.grey['65-128']['coach-scout'].pct[0])}</b></div>
           <div><small>新大师</small><b>${pct(rate('grey','65-128'))}</b></div>
           <div><small>已知规则的上限</small><b>${pct(d.ceilings.find(c=>c.threshold===.5).equal.pct)}</b></div></div>
         <p>两版大师都要自己认出对手。各打 512 场，每场 128 局，从零开始观察。上面只计每场后 64 局。从第一局算起，新大师赢了 ${pct(rate('grey','1-128'))}。</p></div>
        <div><h3>对手中途换成灰狼</h3><div class="pk-bars">${bars}</div>
         <p>前 64 局对手用普通档，第 65 局起改用灰狼。条形长度表示新大师在各阶段的胜率。</p></div>
      </div>
      <details><summary>换一批对手，胜率还会提高吗？</summary>
       <div class="cr-scroll" tabindex="0"><table aria-label="两版大师同骰对照"><thead><tr><th>模拟对手</th><th>每版局数</th><th>旧版研判</th><th>新版应变</th><th>差值（百分点）</th><th>差值的 95% 区间</th></tr></thead><tbody>${rows}</tbody></table></div>
       <p>两版用相同的骰子，每 100 局重新开始观察，从第一局计分。原有 16 位包含旧大师自己。新版在开发时见过这些打法，实战中只靠公开行动判断。历史复测组胜率下降，尤其怕会根据叫骰猜手牌的对手。三组分别统计，无法预测对真人的胜率。</p>
       <p>对灰狼的后半程胜率约 95% 区间为 ${g.grey['65-128']['coach-peak'].pct.slice(1).map(pct).join(' 至 ')}。最优值来自枚举，模拟结果有随机波动。</p>
      </details>
     </section>
     <h2 class="pk-older">其他教练与往期实验</h2>`;
 }
 function download(){
   const a=document.createElement('a');
   a.href=URL.createObjectURL(new Blob([JSON.stringify(PeakScores,null,2)],{type:'application/json'}));
   a.download='DiceLab-应变对照成绩.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
 }
 return {render,download};
})();
