"""Check UI collisions across portrait and landscape desktop/mobile sizes in headless Chrome."""
from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome')
 p=b.new_page(viewport=dict(width=1440,height=900),reduced_motion="reduce")
 p.set_default_timeout(4000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(Path('DiceLab.html').resolve().as_uri())
 def size(w,h):p.set_viewport_size(dict(width=w,height=h))
 def cmd(name,arg=None):p.locator('button[data-cmd="'+name+'"]'+(f'[data-arg="{arg}"]' if arg is not None else '')).first.click()
 def geometry(phase):
    for w,h in [(320,568),(375,667),(393,852),(425,915),(560,790),(690,820),(692,820),(700,790),(820,750),(901,650),(960,630),(991,710),(1024,720),(1090,720),(1170,760),(1280,720),(1440,900),(1512,982),(1920,1080),(568,320),(667,375),(740,360),(844,390),(927,428)]:
        size(w,h)
        bad=p.evaluate("""()=>{
          let rect=x=>x.getBoundingClientRect(), xs=Array.from(document.querySelectorAll('.place .nametag,.place .piece,.place .vessel,.claim,.corners>span,.deck .player-stamp,.deck .desk-tools,.deck .nm-turn,.deck .table-bar,.deck #actions,header nav,.brand,.mast-right')).filter(e=>e.offsetWidth);
          const key=e=>e.classList[0]+(e.closest('.place')?.dataset.slot||'');
          let issues=[];
          const head=rect(document.querySelector('header'));
          if(rect(document.querySelector('nav')).bottom>head.bottom+1)issues.push('wrapped masthead');
          if(document.documentElement.scrollWidth>innerWidth)issues.push('x-overflow');
          if(document.documentElement.scrollHeight>innerHeight+2)issues.push('y-overflow '+(document.documentElement.scrollHeight-innerHeight));
          for(let i=0;i<xs.length;i++)for(let j=i+1;j<xs.length;j++){
            let a=rect(xs[i]),b=rect(xs[j]);
            if(xs[i].matches('.piece')&&xs[j].matches('.piece')&&xs[i].closest('.place')===xs[j].closest('.place'))continue;
            const x=Math.min(a.right,b.right)-Math.max(a.x,b.x),y=Math.min(a.bottom,b.bottom)-Math.max(a.y,b.y);
            if(x>2 && y>2)issues.push(key(xs[i])+'+'+key(xs[j])+' '+Math.round(x)+'x'+Math.round(y))
          }
          return issues;
        }""")
        if bad:errors.append((n,phase,w,h,bad))

    size(1280,860)
 for n in range(2,7):
    cmd('size',n);geometry('ready')
    cmd('scout');cmd('close')
    p.locator('.home-cup').click()
    p.wait_for_selector('[data-cmd=add]:enabled')
    if not p.locator('[data-cmd=face][data-arg="1"]').is_enabled():cmd('add')
    cmd('face',1)
    geometry('bids')
    for i in range(30):
      if not p.locator('[data-cmd=add]').is_enabled():break
      cmd('add')
    cmd('face',6);cmd('raise')
    p.wait_for_selector('.settled');geometry('over')
    cmd('lobby')
 b.close()
 assert not errors,errors
 print('PASS 5 sizes of table, 3 game phases, 24 viewports (360 combinations).')
