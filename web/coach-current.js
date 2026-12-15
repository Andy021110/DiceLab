// The frozen v1 program remains separately replayable. v2 uses a distinct
// storage key. Practice always passes an isolated, per-trial memory object.
(()=>{
 'use strict';
 const one=window.CoachLab,two=window.CoachTransfer,memories=new Map();
 const key=id=>'diceLab.teacher.v2.'+id;
 const list=one.list.map(t=>t.id==='coach-read'?{...t,desc:'每局观察你的第一步，认不出时先用守衡的打法。试试中途变招。'}:t);
 function memory(id){
   if(!memories.has(id)){
     let saved;
     try{saved=JSON.parse(localStorage.getItem(key(id)));}catch{}
     memories.set(id,two.valid(saved)?saved:two.fresh());
   }
   return memories.get(id);
 }
 function start(id,mem){
   if(!one.adaptive(id))return one.start(id,mem);
   return {...two.start(id,mem||memory(id)),revision:2};
 }
 function learn(s,seat,h,won,mem){
   if(!one.adaptive(s.id))return one.learn(s,seat,h,won,mem);
   const current=mem||memory(s.id);
   two.learn(s,seat,h,won,current);
   if(!mem)try{localStorage.setItem(key(s.id),JSON.stringify(current));}catch{}
 }
 function reset(id){
   if(!one.adaptive(id))return one.reset(id);
   memories.delete(id);
   try{localStorage.removeItem(key(id));}catch{}
 }
 const act=(key)=>(s,...args)=>(one.adaptive(s.id)?two:one)[key](s,...args);
 window.CoachLab=Object.freeze({list,adaptive:one.adaptive,fresh:two.fresh,start,learn,reset,
   probs:act('probs'),choose:act('choose'),hint:act('hint')});
})();
