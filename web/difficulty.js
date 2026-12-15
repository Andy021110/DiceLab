// Each tier has a stable opponent. The other versions remain challengeable
// from the laboratory. The live room only needs a name and a strength label.
window.DiceLevels=(()=>{
  'use strict';
  // Members follow research/Levels. The tier 4 pick was updated using research/RoundRobin.
  const tiers=[
    ['入门','last-17',['last-17']],
    ['简单','full-17-s100',['full-17-s400','full-17-s100']],
    ['普通','full-17',['last-43','two-29','full-17','two-17','full-17-s1200','full-29','last-29']],
    ['困难','coach-read',['coach-net','full-43','coach-guard','two-43','coach-read']],
    ['大师','coach-peak',['coach-scout','coach-peak']]
  ].map(([name,pick,members],i)=>Object.freeze({name,pick,members:Object.freeze(members),rank:i+1}));
  // Freeze the five seats in the historical 16-player table.
  const archivedPicks=Object.freeze(['last-17','full-17-s100','full-17','coach-read','coach-scout']);
  const models=tiers.flatMap(t=>t.members);
  const compare=(a,b)=>models.indexOf(a.id)-models.indexOf(b.id);
  const byModel=new Map(tiers.flatMap(t=>t.members.map(id=>[id,t])));
  const of=id=>byModel.get(id)||(window.BenchRoom?.find(id)?{name:'专项陪练',rank:0}:undefined)||(window.PerfectPractice?.find(id)?{name:'最优跟练',rank:0}:undefined);
  function stars(rank){
    if(!rank)return '';
    return '<span class="level-stars" aria-hidden="true">'+Array.from({length:5},(_,i)=>
      `<svg viewBox="0 0 20 20" class="${i<rank?'lit':''}"><path d="M10 1.3l2.68 5.53 6.07.87-4.4 4.3 1.04 6.05L10 15.2l-5.39 2.85 1.04-6.05-4.4-4.3 6.07-.87Z"/></svg>`
    ).join('')+'</span>';
  }
  const storageKey='diceLab.difficulty.v1';
  function saved(){
    try{return tiers.find(t=>t.rank===Number(localStorage.getItem(storageKey)))?.pick;}catch{}
  }
  function remember(tier){
    try{localStorage.setItem(storageKey,String(tier.rank));}catch{}
  }
  function show(id,{modal,icon,die}){
    const selected=of(id);
    const buttons=tiers.map(t=>{
      const current=t===selected;
      return `<button type="button" data-cmd="difficulty" data-arg="${t.rank}" aria-pressed="${current}">
        ${die(t.rank)}<b>${t.name}</b>${stars(t.rank)}
        <span class="level-mark">${current?icon('check',18):''}</span>
      </button>`;
    });
    modal('选择对手难度',`<div class="level-picker" role="group" aria-label="从易到难">${buttons.join('')}</div>
      <button class="level-coach" data-cmd="coaches">${icon('bot',18)}指定教练 ${icon('next',15)}</button>`);
  }
  return Object.freeze({tiers:Object.freeze(tiers),archivedPicks,of,compare,stars,saved,remember,show});
})();
