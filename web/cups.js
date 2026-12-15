// Each leather cup is rendered from a model, with a separate contact shadow.
(() => {
  function cup(mine,active=false,slot=0){
    const node=active?'button':'div';
    const color=mine?'home':slot;
    const render='<span class="vessel finish-'+color+'" aria-hidden="true"></span>';
    return '<'+node+' class="cup-holder '+(mine?'home-cup':'away-cup')+'" '+(active?'data-cmd="shake" aria-label="摇自己的骰盅，可按住左右拖动"':'aria-hidden="true"')+'><span class="cup-shadow"></span><span class="cup-drag"><span class="cup-motion">'+render+'</span></span></'+node+'>';
  }
  // Adjacencies of right-handed dice, rotated as a rigid body. Opposite faces sum to seven.
  const sides=[null,[2,3],[6,3],[2,6],[2,1],[1,3],[2,4]];
  function solids(values,die){
    // This markup also serves as the no-canvas and reduced-motion render.
    return values.map((f,i)=>`<span class="roll-path" data-up="${f}" style="--i:${i}"><span class="cube">${die(f,'rest-face')}</span></span>`).join('');
  }

  const bounded=x=>Math.max(0,Math.min(1,x));
  const PI=Math.PI, TAU=PI*2;
  let variant=0, frame=0;
  // Visual choreography is independent of the dice source, the hidden hands,
  // policy sampling and the simulation seed. Preserve a roll on subsequent bids.
  function pose(slot,i,compact){
    const n=variant*73+slot*37+i*319;
    const mix=k=>{
      const r=Math.sin((n+k*2971)*1.2903)*43758.5453;
      return 2*(r-Math.floor(r))-1;
    };
    return {
      dx:.017*mix(4),
      dy:compact ? .048*mix(1) : .128*mix(2)+[-.049,.039,.047,.021,-.044][i],
      angle:((compact?7:11)*mix(7)+mix(5))*PI/180,
      drift:mix(3),
      salt:mix(8),
      spin:(i%2 ? -1 : 1)*(.77+.21*mix(6))
    };
  }
  function place(node,p){
    node.style.setProperty('--scatter',`translate(${100*p.dx}%,${100*p.dy}%) rotate(${p.angle}rad)`);
  }

  // Three local axes expressed in camera coordinates. +Z points to the viewer.
  function basis(rx,ry,rz){
    const c=Math.cos(rx),s=Math.sin(rx),d=Math.cos(ry),t=Math.sin(ry),e=Math.cos(rz),v=Math.sin(rz);
    return [[e*d,v*d,-t],
            [e*t*s-v*c,v*t*s+e*c,d*s],
            [e*t*c+v*s,v*t*c-e*s,d*c]];
  }
  // A rounded die is the Minkowski sum of an inset cube and a small ball.
  // Their orthographic projections add too. Stroke the trimmed convex hull
  // with a circular pen, so the silhouette stays closed even on a corner.
  function outline(g,axes){
    const a=.36, corners=[];
    for(let j=0;j<8;j++){
      let x=0,y=0;
      for(let k=0;k<3;k++){
        const z=(j>>k)&1?a:-a,axis=axes[k];
        x+=z*axis[0];y+=z*axis[1];
      }
      corners.push([x,y]);
    }
    corners.sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
    const hull=[];
    for(let pass=0;pass<2;pass++){
      const limit=hull.length+2;
      for(const p of corners){
        while(hull.length>=limit){
          const b=hull[hull.length-1],a=hull[hull.length-2];
          if((b[0]-a[0])*(p[1]-a[1])>(b[1]-a[1])*(p[0]-a[0]))break;
          hull.pop();
        }
        hull.push(p);
      }
      hull.pop();corners.reverse();
    }
    g.beginPath();
    for(const [x,y] of hull)g.lineTo(x,y);
    g.closePath();
    const wash=g.createLinearGradient(-.24,-.5,.14,.51);
    wash.addColorStop(0,'#fffdf7');
    wash.addColorStop(.43,'#f0e3c9');
    wash.addColorStop(.87,'#c5ac88');
    wash.addColorStop(1,'#998164');
    g.fillStyle=g.strokeStyle=wash;
    g.lineWidth=.28;g.lineJoin='round';
    g.fill();g.stroke();
  }
  const pips=[[],[5],[3,7],[3,5,7],[1,3,7,9],[1,3,5,7,9],[1,3,4,6,7,9]];
  function surface(f){
    // Bake the enamel and concave pip rims once per face at a common scale.
    const c=document.createElement('canvas');
    c.width=c.height=192;
    const g=c.getContext('2d');
    g.scale(c.width,c.width);
    g.beginPath();
    g.roundRect(.004,.004,.992,.992,.15);
    g.clip();
    const body=g.createLinearGradient(.18,0,.83,1);
    body.addColorStop(0,'#fffefa');body.addColorStop(.56,'#fff8e8');body.addColorStop(1,'#efe0c4');
    g.fillStyle=body;g.fillRect(0,0,1,1);
    const rim=g.createLinearGradient(0,0,0,1);
    rim.addColorStop(0,'#ffffff');rim.addColorStop(.35,'#ffffff42');rim.addColorStop(.84,'#e4d2aa30');rim.addColorStop(1,'#b8996c88');
    g.lineWidth=.041;g.strokeStyle=rim;g.stroke();
    for(const p of pips[f]){
      const red=f===1||f===4;
      const x=.262+((p-1)%3)*.238,y=.262+Math.floor((p-1)/3)*.238,r=f===1 ? .158 : .101;
      const ink=g.createLinearGradient(x-r*.24,y-r,x+r*.23,y+r);
      for(const [t,col] of (red?[[0,'#510909'],[.35,'#ae1c16'],[1,'#ee5841']]:[[0,'#060b13'],[.45,'#15242d'],[1,'#354d55']]))ink.addColorStop(t,col);
      g.beginPath();g.arc(x,y+.009,r+.008,0,TAU);g.fillStyle='#ffffffca';g.fill();
      g.beginPath();g.arc(x,y,r,0,TAU);g.fillStyle=ink;g.fill();
    }
    return c;
  }
  let textures;
  function paint(g,d){
    const A=basis(d.rx,d.ry,d.rz);
    const f=d.up,[top,right]=sides[f];
    g.save();
    g.translate(d.x,d.y-d.lift);g.scale(d.scale,d.scale);
    outline(g,A);
    for(let k=0;k<3;k++){
      const a=A[k],z=Math.abs(a[2]);
      if(z<.048)continue;
      const sign=Math.sign(a[2]);
      const x=a[0]*sign,y=a[1]*sign;
      const u=k===0?A[2]:A[0], v=k===1?A[2]:A[1];
      const face=k===0?(sign>0?right:7-right):k===1?(sign<0?top:7-top):(sign>0?f:7-f);
      // Move the shading toward warm brown, not gray, on faces away from
      // the high-left key. Pull grazing faces in to stay within the bevel.
      const size=.73+.27*z;
      const flip=k===2?sign:-sign;
      g.save();
      g.transform(u[0]*flip,u[1]*flip,v[0],v[1],x*.49,y*.49);
      // At the end of the roll the near edge becomes the narrow ivory
      // bevel of the stationary die. Suppress compressed side markings.
      if(k!==2)g.globalAlpha=bounded((1-d.t)*7);
      g.drawImage(textures[face],-size/2,-size/2,size,size);
      const light=bounded(.25+.73*z-.24*x-.28*y);
      if(light<.965){
        g.beginPath();g.roundRect(-size/2,-size/2,size,size,.15*size);
        g.fillStyle=`rgba(93,62,29,${.57*(1-light)})`;g.fill();
      }
      g.restore();
    }
    g.restore();
  }
  function shade(g,d){
    g.save();
    g.translate(d.x+.07*d.scale+d.lift*.16,d.y+.22*d.scale);
    g.scale(d.scale*(1+.24*d.lift),d.scale*(.79+.1*d.lift));
    const a=g.createRadialGradient(0,0,.05,0,0,.86);
    a.addColorStop(0,'#030c08db');a.addColorStop(.51,'#020b07ac');a.addColorStop(.8,'#05120b36');a.addColorStop(1,'#00000000');
    g.globalAlpha=1-.8*d.lift;
    g.fillStyle=a;g.fillRect(-1,-1,2,2);g.restore();
  }

  // Flight intervals shrink by restitution e. Maximum bounce height shrinks
  // by e² as in a ball under constant gravity. Units are projected die widths.
  function hop(t,h){
    for(let stride=.48;stride>.045;stride*=.48,h*=.48*.48){
      if(t<=stride){
        const u=t/stride;
        return h*4*u*(1-u);
      }
      t-=stride;
    }
    return 0;
  }
  function advance(d,ms,compact){
    const t=d.t=bounded((ms-d.start)/d.duration);
    const speed=1-t, travel=1-speed*speed*speed;
    d.lift=hop(t,compact ? .28+.095*d.drift:.46+.11*d.drift);
    const damped=speed*speed;
    const roll=Math.sin(6*PI*t)*damped;
    d.scale=.41+.59*travel+.045*d.lift;
    // The DOM slot tracks the upper face. The center of a tilted body
    // sits below that by sin(pitch) times its half-depth.
    const pitch=.135,offset=.49*Math.sin(pitch)*(1-damped);
    d.x=d.x0+(d.tx-d.x0)*travel+.095*d.drift*roll-offset*Math.sin(d.angle);
    d.y=d.y0+(d.ty-d.y0)*travel+.085*d.salt*roll+offset*Math.cos(d.angle);
    d.rx=pitch+d.spin*TAU*damped+.25*roll;
    d.ry=-(d.tx-d.x0)*2.63*damped+d.drift*1.25*damped+.14*roll;
    d.rz=d.angle+d.salt*2.35*damped+.05*roll;
  }
  // Resolve projected contacts before painting. Shadows remain on the cloth.
  function separate(dice){
    for(let pass=0;pass<3;pass++){
      for(let i=0;i<dice.length;i++)for(let j=0;j<i;j++){
        const a=dice[i],b=dice[j],dx=a.x-b.x,dy=a.y-b.y,dz=a.lift-b.lift;
        const l=Math.sqrt(dx*dx+dy*dy+dz*dz)||.001;
        const r=(a.scale+b.scale)*(.523+.057*(1-Math.min(a.t,b.t)));
        if(l>=r)continue;
        const n=(r-l)/l*.5;
        a.x+=dx*n;b.x-=dx*n;
        a.y+=dy*n;b.y-=dy*n;
      }
    }
  }

  function makeRoll(host){
    const seat=host.closest('.place'),slot=+seat.dataset.slot;
    const guest=seat.classList.contains('guest'),compact=guest&&!!host.closest('.party');
    const paths=[...host.querySelectorAll('.roll-path')];
    const lag=parseFloat(getComputedStyle(seat).getPropertyValue('--lag'))||0;
    const release=guest?238+2*lag:128;
    const canvas=document.createElement('canvas');
    canvas.className='roll-projection';
    const g=canvas.getContext('2d');
    if(!g||typeof g.roundRect!=='function')return null;
    const dice=paths.map((el,i)=>{
      const p=pose(slot,i,compact);
      return {...p,up:+el.dataset.up,start:release+17+15*p.drift,duration:(guest?690:595)+36*p.salt};
    });
    const finish=Math.max(...dice.map(d=>d.start+d.duration));
    let originX,originY,edge,px,lastMix=-1;
    function measure(){
      const table=host.getBoundingClientRect(), cup=host.parentNode.getBoundingClientRect();
      const mid=table.top+table.height*.5;
      edge=paths[0].getBoundingClientRect().width;
      if(!(edge>0))return;
      // Use actual DOM layout slots as targets: the CSS grid changes to 3+2
      // at the guest seats, and the release point can lie above the final row.
      const anchor=(cup.top+.72*cup.height-mid)/edge;
      const pad=edge*1.04, extra=Math.max(0,-anchor*edge);
      const w=table.width+pad*2,h=table.height+pad*2+extra;
      canvas.style.cssText=`left:${-pad}px;top:${-pad-extra}px;width:${w}px;height:${h}px`;
      px=Math.min(2.25,Math.max(1.28,window.devicePixelRatio||1),Math.sqrt(780000/(w*h)));
      canvas.width=Math.ceil(w*px);canvas.height=Math.ceil(h*px);
      originX=w*.5;originY=(h+extra)*.5;
      for(let i=0;i<dice.length;i++){
        const d=dice[i],rect=paths[i].getBoundingClientRect();
        d.tx=(rect.left+rect.width*.5-table.left-table.width*.5)/edge+d.dx;
        d.ty=(rect.top+rect.height*.5-mid)/edge+d.dy;
        d.x0=d.tx*(compact ? .41 : .19);
        d.y0=anchor+d.ty*.24+(i%2 ? .064 : -.066);
      }
    }
    measure();
    if(!edge)return null;
    host.append(canvas);
    return {measure,draw(ms){
      if(!edge)return false;
      const mix=bounded((ms-finish+24)/68);
      if(lastMix!==mix)host.style.setProperty('--rest',String(bounded(2*mix)));
      const fade=bounded(2*(1-mix))*bounded((ms-release)/45);
      if(lastMix!==mix||fade<1||canvas.style.opacity!=='1')canvas.style.opacity=String(fade);
      lastMix=mix;
      if(ms<release)return true;
      if(mix===1){
        canvas.remove();
        return false;
      }
      g.resetTransform();
      g.clearRect(0,0,canvas.width,canvas.height);
      g.setTransform(px*edge,0,0,px*edge,originX*px,originY*px);
      for(const d of dice)advance(d,ms,compact);
      separate(dice);
      for(const d of dice)shade(g,d);
      const order=dice.slice().sort((a,b)=>(a.y+a.lift)-(b.y+b.lift));
      for(const d of order)paint(g,d);
      return true;
    }};
  }

  // On small screens the action bar may change height on the first bid.
  // Match the last on-screen position, then ease into any new seat geometry.
  let landing=new Map();
  function align(rows,rolling){
    const from=landing;
    landing=new Map();
    if(!rolling&&!from.size)return;
    for(const row of rows){
      const slot=row.closest('.place').dataset.slot;
      const box=row.getBoundingClientRect();
      const cx=box.left+box.width*.5,cy=box.top+box.height*.5;
      if(rolling)landing.set(slot,{cx,cy});
      const prev=from.get(slot);
      if(rolling||!prev||!row.animate)continue;
      const x=prev.cx-cx,y=prev.cy-cy,d=Math.hypot(x,y);
      if(d>.5&&d<26){
        row.animate([{transform:`translate(${x}px,${y}px)`},{transform:'none'}],
          {duration:155,easing:'ease-out'});
      }
    }
  }
  let observer;
  function animate(phase){
    cancelAnimationFrame(frame);
    observer?.disconnect();
    if(phase==='shaking')variant++;
    const salon=document.querySelector('.salon');
    if(!salon)return;
    const started=performance.now();
    const rows=salon.querySelectorAll('.place .dice-row,.place .rolling-dice');
    for(const row of rows){
      const seat=row.closest('.place'),compact=!!row.closest('.party')&&seat.classList.contains('guest');
      row.querySelectorAll('.piece,.roll-path').forEach((el,i)=>place(el,pose(+seat.dataset.slot,i,compact)));
    }
    if(matchMedia('(prefers-reduced-motion:reduce)').matches){landing.clear();return;}
    const rolling=phase==='lifting'||phase==='opening';
    align(rows,rolling);
    if(!rolling)return;
    const hands=[...salon.querySelectorAll('.rolling-dice')];
    if(!hands.length)return;
    function fallback(){
      observer?.disconnect();
      for(const hand of hands){
        hand.querySelector('canvas.roll-projection')?.remove();
        hand.style.removeProperty('--rest');
      }
    }
    try{
      let active=hands.map(makeRoll).filter(Boolean);
      if(!active.length)return;
      if(!textures)textures=[null,1,2,3,4,5,6].map(f=>f&&surface(f));
      if(window.ResizeObserver){
        let w=salon.clientWidth,h=salon.clientHeight;
        observer=new ResizeObserver(()=>{
          if(w===salon.clientWidth&&h===salon.clientHeight)return;
          w=salon.clientWidth;h=salon.clientHeight;
          align(rows,true);
          active.forEach(r=>r.measure());
        });
        observer.observe(salon);
      }
      function tick(now){
        if(!salon.isConnected){observer?.disconnect();return;}
        try{
          active=active.filter(r=>r.draw(now-started));
          if(active.length)frame=requestAnimationFrame(tick);
          else observer?.disconnect();
        }catch{fallback();}
      }
      tick(started);
    }catch{fallback();}
  }
  window.DiceCups={cup,solids,animate};
})();
