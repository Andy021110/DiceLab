// A cup, five acrylic dice, and a felt-covered table. Generated locally at the
// output sample rate. Each gesture is one buffer, independent of render timing.
(() => {
  'use strict';
  const active = new Set();
  let ctx, enabled = true;

  // Measured in Hz, amplitude, milliseconds to decay by 1/e. The hollow cup
  // and the underside of the table ring longer than two dice hitting edges.
  const wall = [[425,.18,10],[688,.23,6.7],[1033,.18,6],[1517,.18,6.2],
                [2235,.17,4.9],[2901,.14,3.4],[3960,.138,3.6],[5704,.08,2.7]];
  const edge = [[1078,.12,2.3],[1730,.17,2.8],[2374,.23,3.7],[3227,.28,3.1],
                [4361,.28,3.1],[5593,.2,2.7],[7290,.16,1.9],[9058,.09,1.6]];
  const felt = [[167,.14,6],[337,.15,5],[513,.17,4],[1054,.14,2],
                [1511,.12,1.7],[2484,.12,1.3],[3960,.06,1]];
  const foot = [[104,.19,24],[151,.27,15],[238,.25,13],[355,.17,10],
                [518,.17,6],[814,.11,4.4],[1478,.08,3.8],[2207,.07,2.5]];
  const wood = [[262,.23,19],[479,.24,14],[762,.21,10],[1240,.13,7],
                [1680,.12,5.5],[2760,.11,4],[3690,.07,2.1]];
  // A struck wooden bar, expressed as ratios to its fundamental. The short
  // upper partials carry the initial strike; the low tone decays on its own.
  const bar = [[1,.38,137],[2,.08,69],[4.03,.13,37],[9.2,.046,13],[15,.025,6]];
  // Duration in seconds, target RMS. Short interface sounds sit below the dice.
  const gestures = {shake:[.986,.046],lift:[.592,.034],reveal:[.515,.027]};
  const cues = {
    select:[.094,.016], seat:[.207,.019], raise:[.231,.031],
    answer:[.176,.026], open:[.15,.028], win:[.74,.030], loss:[.65,.024]
  };
  const uniform = (a,b) => a+Math.random()*(b-a);

  function render(kind,[duration,target]) {
    const sr = ctx.sampleRate;
    const length = Math.ceil(sr * duration);
    const out = ctx.createBuffer(2,length,sr);
    const l = out.getChannelData(0), r = out.getChannelData(1);
    const size = uniform(.955,1.045);

    // Fast exponentially damped modal synthesis. A new contact changes the
    // excitation, but the same cup's resonant frequencies remain nearly fixed.
    function knock(t,pan,energy,material,pitch=1) {
      const start = Math.round(t*sr), L=energy*(1-pan), R=energy*(1+pan);
      const tuned=material===bar;
      for (const [hz,g,tau] of material) {
        const f = hz*pitch*(tuned ? 1 : uniform(.982,1.018));
        if(f>sr*.46)continue;
        const w=2*Math.PI*f/sr, decay=tau*.001*sr*uniform(.83,1.17);
        const d=Math.exp(-1/decay), a=2*d*Math.cos(w), b=d*d;
        const end=Math.min(length,start+Math.ceil(6*decay));
        let prev=0, x=g*(tuned ? 1 : uniform(.55,1.25))*Math.sin(w);
        for(let i=start;i<end;i++){
          l[i]+=x*L; r[i]+=x*R;
          const y=a*x-b*prev;
          prev=x; x=y;
        }
      }
      if(tuned)return;
      // Brief non-tonal snap at first contact, duller on the cloth.
      const hard=material===edge, lp=hard?9200:material===wall?5600:2400;
      const stop=Math.min(length,start+Math.ceil(sr*.006));
      const a=1-Math.exp(-2*Math.PI*lp/sr), d=Math.exp(-1/(sr*(hard ? .00053 : .001)));
      let x=0, level=hard ? .57 : material===wall ? .29 : .24;
      for(let i=start;i<stop;i++){
        x+=a*(Math.random()*2-1-x);
        l[i]+=level*x*L; r[i]+=level*x*R; level*=d;
      }
    }

    // Sliding rim and air movement, noise between two soft low-pass cutoffs.
    function brush(t,duration,pan,energy,bright) {
      const start=Math.round(t*sr), n=Math.round(sr*duration);
      const a=1-Math.exp(-2*Math.PI*bright/sr), b=1-Math.exp(-2*Math.PI*160/sr);
      let low=0, high=0;
      for(let i=0;i<n && start+i<length;i++){
        const x=Math.random()*2-1;
        low+=a*(x-low); high+=b*(x-high);
        const y=(low-high)*Math.sin(Math.PI*i/n)*energy;
        l[start+i]+=y*(1-pan); r[start+i]+=y*(1+pan);
      }
    }

    function table(t,p,energy) {
      knock(t,p,energy,foot,size);
      knock(t+.001,p,.44*energy,wall,.9*size);
      knock(t+uniform(.008,.015),p,.25*energy,foot,1.12*size);
      brush(t,.048,p,.07*energy,1550);
    }

    if(kind==='select'){
      // A single die tips over a corner with one quiet rebound.
      knock(.001,.12,.62,felt,1.23*size);
      knock(.002,.12,.28,edge,.97*size);
      knock(.026,.16,.21,felt,1.08*size);
    } else if(kind==='seat'){
      brush(.001,.116,0,.19,1850);
      knock(.012,-.19,.47,wood,.91*size);
      knock(.088,.19,.55,wood,1.24*size);
      knock(.092,.17,.19,wall,1.16*size);
    } else if(kind==='raise'){
      table(.009,.09,.91);
      knock(.016,.1,.34,wood,.92*size);
      knock(.034,.16,.18,edge,.88*size);
      knock(.065,.11,.19,felt);
    } else if(kind==='answer'){
      // Responses come from across the table, with a brighter, drier knock.
      knock(.003,-.16,.74,wood,1.24*size);
      knock(.008,-.14,.27,wall,1.03*size);
      knock(.038,-.12,.23,wood,1.15*size);
    } else if(kind==='open'){
      knock(.002,-.025,.83,wood,.81*size);
      knock(.006,0,.57,foot,.92*size);
      knock(.067,.035,.5,wood,.93*size);
      brush(.068,.075,0,.085,1450);
    } else if(kind==='win'||kind==='loss'){
      // A short rising D6 or a muted descending minor triad. No sustained bed.
      const notes=kind==='win'
        ? [[0,146.83,.76,-.04],[.008,293.66,.86,-.18],[.081,369.99,.58,.09],
           [.139,440,.55,-.06],[.207,493.88,.45,.21]]
        : [[0,220,.78,.12],[.093,174.61,.59,-.12],[.17,146.83,.76,0]];
      for(const [t,f,level,pan] of notes){
        knock(t,pan,level,bar,f);
        knock(t+.002,pan,.21*level,wood,.79*size);
      }
      knock(.005,0,.44,foot,size);
    } else if (kind==='shake') {
      const beats=[.06,.18,.30,.42,.54,.65,.75];
      const force=[.78,1,.89,1.08,.93,1.01,.74];
      beats.forEach((t,k)=>{
        const pan=(k%2?1:-1)*.15, power=force[k]*uniform(.91,1.08);
        brush(t-.052,.082,-pan,power*.083,1740);
        for(let j=0;j<5;j++){
          const when=t+(j?j*uniform(.008,.013):0);
          const g=power*uniform(.77,1.1)/(1+j*.38);
          const p=pan+uniform(-.09,.09);
          knock(when,p,g,wall,size);
          knock(when+uniform(.0004,.005),p,g*uniform(.62,1.14),edge,uniform(.88,1.12));
        }
        // Secondary dice-on-dice contacts on the return stroke.
        for(let j=0;j<3;j++){
          knock(t+uniform(.034,.084),pan*.45,power*uniform(.21,.43),edge,uniform(.88,1.17));
        }
      });
      table(.82,0,1.29);
      for(let j=0;j<5;j++){
        const t=.822+j*.0065+uniform(0,.004),p=uniform(-.18,.18);
        knock(t,p,.52,felt);
        knock(t+uniform(.003,.014),p,.22,edge,uniform(.9,1.06));
      }
    } else {
      const reveal=kind==='reveal', side=reveal?-.21:.22;
      brush(.002,.09,side*.5,.15,3600);
      brush(.026,.119,side,.16,870);
      knock(.013,0,.44,wall,.83*size);
      knock(.031,side*.5,.21,foot,size);
      if(!reveal){
        // Each die rocks over its corners independently. Consecutive contacts
        // grow further apart as the angular velocity decays on soft felt.
        for(let j=0;j<5;j++){
          const pan=(j-2)*.165;
          let t=uniform(.059,.164), dt=uniform(.035,.063), gain=uniform(.58,.96);
          const pitch=uniform(.9,1.17);
          for(let k=0;k<8&&t<.426;k++){
            knock(t,pan*(.5+k*.07),gain,felt,pitch);
            if(k<3||Math.random()<.45)knock(t+.0006,pan,gain*(k<2 ? .81 : .42),edge,pitch);
            gain*=uniform(.72,.88); t+=dt; dt*=uniform(1.12,1.34);
          }
        }
        brush(.084,.31,.05,.073,2600);
      } else {
        // The opponent's hand is already settled. Only the cup moves.
        brush(.086,.128,side,.08,1500);
        knock(.121,side,.16,wall,size);
        knock(.125,side,.23,edge,.92);
        brush(.11,.19,side,.045,980);
      }
      const down=reveal ? .36 : .442;
      brush(down-.112,.144,side,.09,1700);
      table(down,side,reveal ? .94 : .78);
      knock(down+.026,side,.25,wall,size);
      knock(down+.003,side,.36,edge,.88);
    }

    // Very short, spectrally damped early reflections; use a backwards pass
    // so the delays never feed back. Leave headroom if two gestures overlap.
    let peak=.01, sumSq=0;
    const delays=[[.0043,.14],[.0094,-.11],[.0171,.09],[.0198,-.068],[.0286,.08],[.0421,.042],[.0563,-.029]];
    for(const [s,g] of delays.map(([s,g])=>[Math.round(sr*s),g]).reverse()){
      for(let i=length-1;i>s+2;i--){
        l[i]+=g*(r[i-s]+r[i-s-1])*.5;
        r[i]+=g*(l[i-s-1]+l[i-s-2])*.5;
      }
    }
    for(let i=0;i<length;i++){
      peak=Math.max(peak,Math.abs(l[i]),Math.abs(r[i]));
      sumSq+=l[i]*l[i]+r[i]*r[i];
    }
    // Aim for even loudness across different collision patterns. A rare
    // coincident clack is softly limited; the quieter textures remain intact.
    const rms=Math.sqrt(sumSq/(length*2));
    const gain=Math.min(.76/peak,target/Math.max(rms,.001));
    for(let i=0;i<length;i++){
      const scale=gain*Math.min(1,(length-1-i)/(sr*.013));
      const a=l[i]*scale,b=r[i]*scale;
      l[i]=a/(1+.52*a*a); r[i]=b/(1+.52*b*b);
    }
    return out;
  }

  function unlock(){
    enabled=true;
    try {
      const AC=window.AudioContext||window.webkitAudioContext;
      if(!AC)return;
      if(!ctx||ctx.state==='closed')ctx=new AC({latencyHint:'interactive'});
      if(ctx.state!=='running')ctx.resume().catch(()=>{});
    } catch { /* Allow silent play if the device has no audio output. */ }
  }
  function play(kind,profile=gestures[kind]){
    if(!enabled)return;
    if(!ctx||ctx.state!=='running')unlock();
    if(!ctx||ctx.state==='closed')return;
    try {
      const source=ctx.createBufferSource(), bus=ctx.createGain();
      source.buffer=render(kind,profile);
      source.connect(bus); bus.connect(ctx.destination);
      const voice={source,bus};
      source.onended=()=>{
        active.delete(voice);
        source.disconnect(); bus.disconnect();
      };
      source.start();
      active.add(voice);
    } catch { /* An interrupted audio device must not interrupt a game. */ }
  }
  function cue(kind){
    if(typeof kind==='string'&&Object.prototype.hasOwnProperty.call(cues,kind))play(kind,cues[kind]);
  }
  function stop(){
    enabled=false;
    for(const {source,bus} of active){
      const t=ctx.currentTime;
      bus.gain.cancelScheduledValues(t);
      bus.gain.setValueAtTime(bus.gain.value,t);
      bus.gain.linearRampToValueAtTime(0,t+.008);
      source.stop(t+.010);
    }
    active.clear();
  }
  window.CupSound=Object.freeze({unlock,cue,shake:()=>play('shake'),lift:()=>play('lift'),
    reveal:()=>play('reveal'),stop});
})();
