// A stable recognizable opponent, C a blind draw per series. All use the
// public two-person game. Neither the group nor the threshold goes to a player.
window.BenchAC=(()=>{
 'use strict';
 return [
   ['a-wolf','A','灰狼',.50,'觉得上一手叫够的机会不到一半就开骰。'],
   ['a-wait','A','慢开',.15,'只要还有一点把握就继续叫，极少开骰。'],
   ['a-check','A','快开',.69,'觉得上一手叫够的机会不足 69% 就开骰。'],
   ['c-steady','C','守门',.57,'估计够数的机会不到 57% 就开，和灰狼只差一点。'],
   ['c-carry','C','跟到底',.04,'只剩不到 4% 的把握才愿意开。'],
   ['c-sure','C','求稳',1,'除非手上就够数，否则直接开骰。']
 ].map(([id,group,name,threshold,description])=>({
   id,group,name,threshold,description,
   create:()=>({games:0}),
   move:(m,hand,h,u)=>DiceTable.choose(2,hand,h,threshold),
   learn(m){m.games++;},
   style:()=>name
 }));
})();

