// Fixed development opponents. The browser and offline judge run this same file.
((window)=>{
  'use strict';
  const table=window.DiceTable;
  const face=a=>(a-1)%6+1, qty=a=>Math.ceil(a/6);
  // Probability that five independent hidden dice contribute at least k matches.
  function tail(k,p){
    if(k<=0)return 1;
    if(k>5)return 0;
    let v=0;
    for(let j=k;j<=5;j++)v+=[1,5,10,10,5,1][j]*p**j*(1-p)**(5-j);
    return v;
  }
  const fair=[1/6,1/3].map(p=>Array.from({length:6},(_,k)=>tail(k,p)));
  function view(hand,h){
    const last=h.at(-1)||12, wild=table.wild(h), c=Array(7).fill(0);
    for(const x of hand)c[x]++;
    const count=(f,on=wild)=>c[f]+(on&&f!==1?c[1]:0);
    const odds=(a,on=wild)=>{
      const f=face(a);
      return fair[+(on&&f!==1)][Math.max(0,qty(a)-count(f,on))]||0;
    };
    return {last,wild,count,odds};
  }

  // Preserve supported bids even after an opponent increases the offer.
  // The first six higher calls cover the minimum allowable count on each face.
  function reserve(hand,h){
    const {last,wild,odds}=view(hand,h);
    let best=0,score=h.length?1-odds(last):-1;
    for(let a=last+1;a<=Math.min(last+6,60);a++){
      const active=wild&&face(a)!==1;
      let backup=0;
      // Evaluate the strongest remaining call after each plausible reply.
      for(let r=a+1;r<=Math.min(a+6,60);r++){
        const on=active&&face(r)!==1;
        let next=0;
        for(let b=r+1;b<=Math.min(r+6,60);b++)next=Math.max(next,odds(b,on));
        backup+=next/6;
      }
      const value=.58*odds(a)+.42*backup;
      if(value>score){score=value;best=a;}
    }
    return best;
  }

  // Negative evidence. Downweight faces passed over at an equal or lower count.
  // This is a subjective, smoothed forecast, not a claim of correct inference.
  function skipped(hand,h){
    const {last,wild,count}=view(hand,h);
    const mass=[0,1,1,1,1,1,1];
    for(let i=h.length-1;i>=0;i-=2){
      const bid=h[i],from=h[i-1]||12;
      for(let a=from+1;a<bid&&a<=from+6;a++){
        const f=face(a);
        if(f!==face(bid))mass[f]*=qty(a)===qty(bid)?.57:.32;
      }
    }
    for(let f=1;f<=6;f++)mass[f]+=.16;
    const sum=mass.reduce((a,b)=>a+b);
    const odds=a=>{
      const f=face(a),p=(mass[f]+(wild&&f!==1?mass[1]:0))/sum;
      return tail(qty(a)-count(f),p);
    };
    let best=0,score=h.length?1-odds(last):-1;
    for(let a=last+1;a<=Math.min(last+6,60);a++){
      const value=odds(a);
      if(value>score){score=value;best=a;}
    }
    return best;
  }

  // The first decision of a hand may be a bluff. Later decisions always use
  // the ordinary count, unaffected by the private random draw used earlier.
  function bluff(hand,h,u){
    const {last,odds,count}=view(hand,h);
    if(h.length&&odds(last)<.24)return 0;
    let strong=0,top=-1;
    const decoys=[];
    for(let a=last+1;a<=Math.min(last+6,60);a++){
      const p=odds(a);
      if(p>=top){strong=a;top=p;}
      if(qty(a)<=4&&count(face(a))<=1&&p>.025)decoys.push(a);
    }
    if(h.length<2&&decoys.length&&u<.22)return decoys[Math.floor((u/.22)*decoys.length)];
    return h.length&&top<.28?0:strong;
  }

  // Isolate opening aggression. Both phases play identically after any opening.
  function paced(high){
    return (hand,h)=>{
      if(h.length)return table.choose(2,hand,h,.5);
      const {odds}=view(hand,h);
      if(high){
        for(let a=60;a>=13;a--)if(odds(a)>=.48)return a;
      }else{
        for(let a=13;a<=18;a++)if(odds(a)>=.52)return a;
      }
      return table.choose(2,hand,[],.5);
    };
  }
  const rule=p=>(hand,h)=>table.choose(2,hand,h,p);
  function bot(id,group,name,description,phases){
    const phase=m=>phases.length===2&&m.games>=32?phases[1]:phases[0];
    return Object.freeze({
      id,group,name,description,
      create(){return {games:0};},
      move(m,hand,h,u){return phase(m)[1](hand,h,u);},
      learn(m,seat,h,won){m.games++;},
      style(m){return phase(m)[0];}
    });
  }
  window.BenchBD=Object.freeze([
    bot('b-reserve','B','留后手','先想想对方再加叫时，还有哪些点数能接。',[['留后手',reserve]]),
    bot('b-skipped','B','看漏招','你跳过哪些点数，它就觉得你手里那些点数可能更少。',[['看漏招',skipped]]),
    bot('b-bluff','B','掺假','首次出招有时会故意叫自己手里很少的点数。',[['掺假',bluff]]),
    bot('d-steady','D','转稳','第 33 局起改用灰狼的打法，比之前更容易开骰。',[['很少开骰',rule(.15)],['灰狼',rule(.50)]]),
    bot('d-relax','D','放松','第 33 局起从经常开骰改成很少开骰。',[['常开骰',rule(.69)],['很少开骰',rule(.15)]]),
    bot('d-pace','D','换节奏','第 33 局起，自己先手时会叫得更高，接招习惯保持不变。',[['低调起叫',paced(false)],['高调起叫',paced(true)]])
  ]);
})(typeof window==='undefined'?globalThis:window);
