// Last Table • Original 32-bar lounge miniature. No samples, I/O or autoplay.
(() => {
  'use strict';
  const beat=60/76, hz=n=>440*2**((n-69)/12);
  // Bass root, four-key voicing. The bass takes the low register alone.
  const chords={
    F: [29,57,60,64,67], F6:[29,57,60,62,67], D:[38,54,60,63,69],
    G: [31,58,62,65,69], C: [36,58,62,64,69], Cb:[36,58,61,64,67],
    A: [33,55,60,64,71], Ab:[32,54,60,65,70], Bb:[34,57,60,62,65],
    Bm:[34,55,60,61,65], E: [40,56,62,65,71], F7:[29,57,62,63,67]
  };
  const form=('F D G C A Ab G Cb F6 D G C A D G F7 '+
              'Bb Bm A D G C F E A D G C F6 D G Cb').split(' ');
  // Play the second eighth a little late. A number pair is [eighth, MIDI note].
  const lines=[
    [[3,76],[4,79],[7,76]], [[0,75],[3,72],[4,69]], [[5,70],[6,74],[7,77]], [[0,76],[4,74]],
    [[1,72],[2,76],[5,79]], [[0,77],[3,75],[4,72]], [], [[5,67],[6,70],[7,73]],
    [[0,74],[3,72],[6,69]], [[2,66],[5,69],[6,72]], [[0,74],[3,77],[4,81]], [[0,79],[2,76]],
    [[5,71],[6,72],[7,76]], [[0,75],[5,72]], [[0,70],[3,69],[4,67]], [],
    [[1,74],[2,77],[4,81],[7,77]], [[0,79],[3,77],[4,73]], [[0,72],[5,71],[6,67]], [[3,66],[4,69],[7,72]],
    [[0,74],[3,77],[6,76]], [[0,74],[5,72],[6,70]], [[0,69],[4,67]], [[5,68],[6,71],[7,74]],
    [[0,76],[3,79],[4,76]], [[0,75],[3,72],[6,69]], [[5,70],[6,74],[7,77]], [[0,76],[3,74],[4,72]],
    [[0,69],[5,67],[6,65]], [[3,66],[4,69]], [[0,70],[4,69],[7,67]], []
  ];

  // Only six short mono buffers. Resample the closest key on playback.
  function timbres(ac){
    const sr=24000;
    function make(seconds,partials=[],filter=0){
      const b=ac.createBuffer(1,Math.ceil(sr*seconds),sr), out=b.getChannelData(0);
      for(const [freq,vol,tau] of partials){
        const w=2*Math.PI*freq/sr, d=Math.exp(-1/(tau*sr)), a=2*d*Math.cos(w), c=d*d;
        let prev=0, x=vol*Math.sin(w);
        for(let i=0;i<out.length;i++){
          out[i]+=x;
          const next=a*x-c*prev;prev=x;x=next;
        }
      }
      let lo=0,hi=0;
      for(let i=0;i<out.length;i++){
        if(filter){
          const n=Math.random()*2-1;
          lo+=.78*(n-lo); hi+=.31*(n-hi);
          out[i]+=(lo-hi)*filter*Math.exp(-7*i/out.length);
        }
        out[i]*=Math.min(1,i/84,(out.length-i-1)/800);
      }
      return b;
    }
    function key(note){
      const f=hz(note);
      // Slightly detuned tine and tone bar. Bell overtones fade first.
      return make(2.7,[[f,.39,.87],[f+.85,.083,.66],[f*2.001,.133,.44],
        [f*3.006,.065,.26],[f*5.014,.042,.112],[f*7.11,.022,.048]]);
    }
    const f=hz(34);
    return {low:key(58),mid:key(67),high:key(76),
      bass:make(1.92,[[f,.49,.66],[2*f,.22,.48],[3.008*f,.11,.33],
        [4.01*f,.052,.18],[5.03*f,.033,.086],[428,.053,.021]],.031),
      brush:make(.39,[],.5),
      hat:make(.26,[[3263,.032,.029],[4142,.027,.031],[5157,.03,.024],[7211,.021,.025]],.36)};
  }

  let ac, bank, current, last;
  function stop(){
    if(!current)return;
    const s=current, ctx=ac, t=ctx.currentTime;
    current=null;
    clearInterval(s.timer);
    const level=s.master.gain;
    level.cancelScheduledValues(t);
    level.setValueAtTime(Math.min(s.vol,Math.max(0,t-s.on)*s.vol/.14),t);
    level.linearRampToValueAtTime(0,t+.135);
    for(const src of s.voices)src.stop(t+.14);
    // Reopening during fade-out reuses the context, not the previous mix.
    setTimeout(()=>{
      s.master.disconnect();
      if(last===s&&!current){
        ac=null;bank=null;last=null;
        ctx.close().catch(()=>{});
      }
    },180);
  }
  function start(){
    if(current)return true;
    const AC=window.AudioContext||window.webkitAudioContext;
    if(!AC)return false;
    try{
      if(!ac||ac.state==='closed'){ac=new AC();bank=null;}
      const ctx=ac;
      const resume=ctx.resume();
      if(!bank)bank=timbres(ctx);
      const master=ctx.createGain(), on=ctx.currentTime;
      const s=current=last={master,on,vol:.15,voices:new Set()};
      resume?.catch(()=>{if(current===s)stop();});
      master.gain.setValueAtTime(0,on);
      master.gain.linearRampToValueAtTime(s.vol,on+.14);
      master.connect(ctx.destination);
      // A pair of quiet, non-regenerating reflections gives the keys space.
      function stereo(input,pan){
        if(!ctx.createStereoPanner)return input;
        const p=ctx.createStereoPanner();p.pan.value=pan;input.connect(p);return p;
      }
      const room=ctx.createGain();room.connect(master);
      const air=ctx.createBiquadFilter();air.frequency.value=2500;room.connect(air);
      for(const [ms,side,g] of [[43,-.72,.16],[84,.7,.109]]){
        const echo=ctx.createDelay(.12), amount=ctx.createGain();
        echo.delayTime.value=ms/1000;amount.gain.value=g;
        air.connect(echo);echo.connect(amount);stereo(amount,side).connect(master);
      }
      let bar=0, time=on+.022, pass=0;
      function voice(type,rate,start,length,v,pan){
        const src=ctx.createBufferSource(), level=ctx.createGain();
        src.buffer=bank[type];src.playbackRate.value=rate;
        level.gain.setValueAtTime(v,start);
        level.gain.setTargetAtTime(0,start+length,.039);
        src.connect(level);stereo(level,pan).connect(room);
        s.voices.add(src);
        src.onended=()=>{s.voices.delete(src);src.disconnect();};
        src.start(start);src.stop(start+length+.19);
      }
      function keys(n,t,len,vel,pan){
        const base=n<63?58:n<72?67:76;
        voice(base===58?'low':base===67?'mid':'high',2**((n-base)/12),t,len,vel,pan);
      }
      function schedule(){
        if(s!==current||time>ctx.currentTime+.32)return;
        time=Math.max(time,ctx.currentTime+.012);
        const [root,...voicing]=chords[form[bar]], next=chords[form[(bar+1)%32]][0];
        const at=i=>time+beat*(i*.5+(i%2 ? .105 : 0));
        const human=()=>.945+.11*Math.random();
        // Soft two-feel with a chromatic approach on alternate bars.
        const walk=bar%4===1||bar%8===6;
        const bass=(n,i,len,g)=>voice('bass',2**((n-34)/12),at(i),len*beat,g,-.035);
        bass(root,0,1.65,.64);
        bass(root+(root>35?-5:7),4,walk ? .8 : 1.5,.53);
        if(walk)bass(next+(root>next?1:-1),6,.74,.39);
        // Roll the chord slightly. Vary the answer on alternate choruses.
        const comp=(i,len,g)=>voicing.forEach((n,k)=>{
          keys(n,at(i)+.009*k,len*beat,g*human(),-.28+.093*k);
        });
        comp(bar%4===3?1:0,bar%2 ? 1.23 : 1.86,.25);
        if(bar%4!==2)comp((bar+pass)%3===0?5:6,.55,.154);
        // Give the rhythm section more space on the second pass.
        const phrase=pass%2&&[1,5,9,13,18,21,26,30].includes(bar)?[]:lines[bar];
        phrase.forEach(([i,n],j)=>{
          const gap=(phrase[j+1]?.[0]??9)-i;
          keys(n,at(i)+.026,Math.min(1.14,(gap*.5-.105)*beat),.38*human(),.19);
        });
        for(const i of [2,6]){
          voice('brush',i===2 ? .74 : .89,at(i)+.01,.37,.107*human(),-.28);
        }
        for(const i of (bar%2?[0,3,4,6,7]:[0,2,3,4,6])){
          voice('hat',.91*human(),at(i),.21,(i%2 ? .067 : .097)*human(),.36);
        }
        time+=4*beat;
        if(++bar===32){bar=0;pass++;}
      }
      schedule();s.timer=setInterval(schedule,165);
      return true;
    }catch{
      if(current)stop();
      else if(ac){ac.close().catch(()=>{});ac=null;bank=null;}
      return false;
    }
  }
  window.RoomJazz=Object.freeze({start,stop});
})();
