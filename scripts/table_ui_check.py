"""Chrome regression tests for the offline table. Run from the DiceLab directory."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright

url=Path('DiceLab.html').resolve().as_uri()
with sync_playwright() as pw:
    b=pw.chromium.launch(channel='chrome')
    page=b.new_page(viewport={'width':1280,'height':830})
    page.set_default_timeout(7500)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(url)
    def button(key,value=None):
        return page.locator('button[data-cmd="'+key+'"]'+('' if value is None else '[data-arg="'+str(value)+'"]'))
    def size(n):
        if button('lobby').count():button('lobby').click()
        button('size',n).click()
    def wait(phase):page.locator('.felt.'+phase).wait_for()
    def shape(n):
        assert page.locator('.felt .place').count()==n
        assert page.locator('.felt .cup-holder').count()==n
        assert page.locator('.felt .piece').count()==0
        assert button('size',n).get_attribute('aria-pressed')=='true'
        assert page.evaluate("""()=>{const parts=Array.from(document.querySelectorAll('.felt .vessel'));
            return new Set(parts.map(x=>getComputedStyle(x).backgroundImage)).size===parts.length &&
                parts.every(x=>getComputedStyle(x).backgroundImage!=='none')}""")
    def validate(row,n,seat):
        assert row['seat']==seat and row['n']==n
        assert all(len(hand)==5 and all(1<=d<=6 for d in hand) for hand in row['hands'])
        assert [d['action'] for d in row['decisions']]==row['history']+[0]
        assert all(d['seat']==i%n for i,d in enumerate(row['decisions']))
        h=row['history']; assert h==sorted(set(h)) and n*6<h[0]<=h[-1]<=30*n
        f=(h[-1]-1)%6+1
        wild=all((a-1)%6!=0 for a in h)
        cnt=sum(x==f or (wild and x==1) for hand in row['hands'] for x in hand)
        winner=(len(h)-int(cnt>=(h[-1]+5)//6))%n
        assert cnt==row['count'] and winner==row['winner']
        assert sum(row['rewards'])==0 and row['rewards'][winner]==1 and row['rewards'][row['loser']]==-1
        assert sorted(row['rewards'])==[-1]+[0]*(n-2)+[1]
    def geometry(n,settled):
        for w,h in [(320,568),(393,852),(700,790),(910,710),(1100,760),(1440,900)]:
            page.set_viewport_size({'width':w,'height':h})
            issues=page.evaluate("""()=>{
              const bad=[], box=x=>x.getBoundingClientRect(), board=box(document.querySelector('.felt'));
              const parts=Array.from(document.querySelectorAll('.place .nametag,.place .piece,.place .vessel,.claim,.corners>span'));
              if(document.documentElement.scrollWidth>innerWidth+1)bad.push('document');
              const name=x=>x.classList.value+' '+(x.closest('.place')?.dataset.slot||'');
              for(const x of parts){
                const a=box(x);
                if(a.x<board.x-1||a.y<board.y-1||a.right>board.right+1||a.bottom>board.bottom+1)bad.push(name(x));
                for(const y of parts){
                  if(x===y||x.matches('.piece,.vessel')&&y.matches('.piece,.vessel'))continue;
                  const d=box(y);
                  if(Math.min(a.right,d.right)-Math.max(a.x,d.x)>2&&Math.min(a.bottom,d.bottom)-Math.max(a.y,d.y)>2)bad.push(name(x)+' overlaps '+name(y))
                }
              }
              return bad;
            }""")
            if issues:errors.append((n,w,h,settled,issues))
        page.set_viewport_size({'width':1280,'height':830})
    for n in [3,4,5,6]:
        size(n);wait('ready');shape(n);geometry(n,False)
        button('scout').click()
        assert page.locator('#modal .participant').count()==n
        button('close').click()
        page.locator('button.home-cup').click()
        wait('shaking')
        assert page.locator('.shaking .cup-motion').count()==n
        assert page.evaluate("()=>Array.from(document.querySelectorAll('.cup-motion')).every(el=>getComputedStyle(el).animationName.startsWith('rattle'))")
        assert page.locator('[data-cmd=size]:disabled').count()==5
        wait('lifting')
        assert page.locator('.lifting .cube').count()==5
        wait('bids')
        assert page.locator('.guest .away-cup').count()==n-1 and page.locator('.guest .piece').count()==0
        assert page.locator('.local .piece').count()==5
        assert button('challenge').is_disabled()
        assert page.locator('.stepper strong').inner_text()==str(n+1)
        if n==6:
            for _ in range(30-(n+1)):button('add').click()
            assert button('add').is_disabled()
            button('face',6).click()
        elif n==5:button('face',1).click()
        else:button('face',5).click()
        button('raise').click()
        if n==5:assert page.locator('.wild.off').count()==1
        page.wait_for_selector('.opening, [data-cmd=challenge]:enabled')
        if button('challenge').count() and button('challenge').is_enabled():button('challenge').click()
        wait('opening')
        assert page.locator('.opening .guest .cube').count()==5*(n-1)
        wait('settled');geometry(n,True)
        assert page.locator('.settled .piece').count()==5*n
        assert page.locator('.won').count()==page.locator('.lost').count()==1
        hits=page.locator('.piece.hit').count()
        button('history').click()
        assert page.locator('.moves li').count()>=2
        button('close').click()
        button('review').click()
        page.wait_for_selector('.totals')
        assert page.locator('.totals>div').count()==n
        with page.expect_download() as dl:button('export').click()
        row=json.loads(dl.value.path().read_text())
        validate(row,n,0)
        assert hits==row['count']
        if n==6:assert row['history']==[180]
        button('prev').click()
        assert page.locator('.piece').count()==5
        page.select_option('#view','both')
        assert page.locator('.piece').count()==n*5
        page.locator('nav a[href="#play"]').click();wait('settled')
        print(n,'seats verified, history',row['history'],'winning seat',row['winner'])
    page.emulate_media(reduced_motion='reduce')
    button('new').click();page.wait_for_selector('.settled, [data-cmd=challenge]:enabled')
    if button('challenge').count() and button('challenge').is_enabled():button('challenge').click()
    wait('settled')
    row=page.evaluate("JSON.parse(localStorage.getItem('diceLab.singleHand.v1'))[0]")
    assert row['seat']==5 and row['n']==6
    size(2);wait('ready')
    assert page.locator('.score b').all_inner_texts()==['0','0']
    size(6);wait('ready')
    page.reload();wait('ready');shape(6)
    page.locator('nav a[href="#replay"]').click()
    page.wait_for_selector('.replaying')
    assert page.locator('#game-id option').count()==7 # five local games and two archived specimens
    page.locator('nav a[href="#play"]').click();wait('ready');size(2)
    button('scout').click()
    assert page.locator('.level-picker button').count()==5
    button('close').click()
    assert page.locator('.ready .cup-holder').count()==2
    assert not errors,errors
    print('Passed multi-table layout, shaking, hidden hands, turns, reveals, scores, replay, archive and export.')
    b.close()
