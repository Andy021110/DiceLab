// Guided play is isolated from the match in progress, scores and replay archive.
(() => {
 'use strict';
 function render({app,room,die,icon,announce,cue}) {
  const hands=[[1,5,5,2,6],[2,4,4,5,6]], model='full-17';
  const button=(id,t,prime=false)=>`<button data-how="${id}" class="${prime?'lg-main':'lg-alt'}">${t}</button>`;
  const go=`<a href="#play" class="lg-close">${icon('prev',15)}回牌桌</a>`;
  const seen=[17,35];
  const probs=Dice.infer(model,hands[0],seen,0).probs;
  const suggest=Dice.legal(seen).sort((a,b)=>probs[b]-probs[a])[0];
  let page=0,miss=false;
  function paint(){
   const done=page>=3, opened=page===3;
   const history=page<2?[]:page===4?[...seen,41]:seen;
   const g={model,n:2,seat:0,hands,history,done,...(done?DiceTable.settle(hands,history):{})};
   let title,tip,speech,buttons,sub;
   if(!page){
     title='你手里有几个 5？';tip=miss?'别漏掉红色的 1，它也能算作 5。':'看看下方五颗骰子。1 点是万能的，也能当 5。';
     speech='先看你的骰子。';sub='跟着赤狐玩一局';
     buttons=button('two','2 个')+button('three','3 个',true);
   }else if(page===1){
     title='你已经有 3 个 5';tip='叫「3 个 5」，就是猜两人合起来至少有 3 个 5。';
     speech='你先叫，试试看。';sub='两个 5，加一个万能的 1';
     buttons=button('call','叫 3 个 5',true);
   }else if(page===2){
     title='赤狐叫了 6 个 5';tip='不信就开骰，双方亮出骰子。想继续就往上叫。';speech='我叫 6 个 5。';
     sub='你叫了 3 个 5，赤狐加到了 6 个';
     buttons=button('open','开骰',true)+button('raise','叫 7 个 5');
   }else{
     title=(g.winner===0?'你赢了':'这次你输了')+'，全桌只有 '+g.count+' 个 5';
     speech=opened?'被你看穿了！':'我开骰！';
     sub=opened?'你开了赤狐的 6 个 5':'你叫 7 个 5，赤狐开骰';
     tip=opened?'你的 3 个加上赤狐的 1 个，不够 6 个。开骰的人赢。':'你的 3 个加上赤狐的 1 个，不够 7 个。叫骰的人输。';
     buttons=button('again','换个选择')+'<a class="lg-main" href="#arena">帮我想个打法 '+icon('next',17)+'</a>';
   }
   const footer=page===2?`<span class="lg-advice">${icon('bot',18)}AI 建议${NextMove.text(suggest)}。要凑够 6 个，赤狐手里还得有至少 3 个。</span>`:
       done?'够数，叫的人赢。不够，开的人赢。':page===1?'双人局至少从 3 个起叫。':'每人 5 颗骰子，对方的暂时看不见。';
   app.innerHTML=`<div class="room-view live-grid first-game">
     ${room.felt(g,done?'result':'bids',1,false)}
     <section class="lg-bar"><div class="lg-note">${footer}</div><div class="lg-choices">${buttons}</div></section></div>`;
   const board=app.querySelector('.first-game'),q=k=>board.querySelector(k);
   q('.nametag.opponent')?.remove();
   q('.recent')?.remove();
   q('.corners')?.remove();
   q('.speech').textContent=speech;
   q('.claim').innerHTML=`<small>${sub}</small><strong>${title}</strong><p>${tip}</p>`;
   q('.salon').insertAdjacentHTML('beforeend',go+'<div class="lg-steps"><span>双人示范局</span>'+[0,1,2,3].map(i=>`<i class="${page>=i?'on':''}"></i>`).join('')+'</div>');
   if(!done&&page>=1)board.querySelectorAll('.piece').forEach((el,i)=>el.classList.add(i<3?'hit':'dim'));
   q('.claim').setAttribute('role','status');
   announce(title+'。'+tip);
   board.onclick=e=>{
     const b=e.target.closest('[data-how]');
     if(!b)return;
     const k=b.dataset.how;
     cue(k==='open'?'open':'select');
     if(k==='two'){
       miss=true;
       page=0;
     }else page={three:1,call:2,open:3,raise:4,again:2}[k];
     paint();
   };
  }
  paint();
 }
 window.FirstGame={render};
})();
