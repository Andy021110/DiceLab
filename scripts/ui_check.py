from playwright.sync_api import sync_playwright
from pathlib import Path
import sys,json, tempfile
tmp=tempfile.TemporaryDirectory()
url=Path(sys.argv[1] if len(sys.argv)>1 else 'DiceLab.html').resolve().as_uri()
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',headless=True)
    page=b.new_page(viewport={'width':1280,'height':840})
    errs=[]
    page.on('pageerror',lambda e:errs.append(str(e)))
    page.set_default_timeout(4500)
    page.goto(url,wait_until='networkidle')
    page.wait_for_timeout(700)
    def click(cmd,arg=None):
        sel=f'button[data-cmd="{cmd}"]'
        if arg!=None:sel+=f'[data-arg="{arg}"]'
        page.locator(sel).first.click()
    def go(where):
        area = '#lab-nav' if where in ('lens','train','research') else 'header nav'
        if area=='#lab-nav' and not page.locator(area).is_visible():
            page.locator('header nav a[href="#tests"]').click()
        page.locator(f'{area} a[href="#{where}"]').click()
        page.wait_for_timeout(100)
    def snap(which):
        page.screenshot(path=str(Path(tmp.name)/(which+'.png')),full_page=True)
    jazz=page.locator('[data-cmd=jazz]')
    assert jazz.get_attribute('aria-pressed')=='false'
    click('jazz')
    assert jazz.get_attribute('aria-pressed')=='true'
    go('replay')
    assert jazz.is_hidden()
    go('play')
    assert jazz.get_attribute('aria-pressed')=='true'
    click('sound')
    assert jazz.get_attribute('aria-pressed')=='false'
    click('sound');click('rules');page.keyboard.press('Escape')
    assert page.locator('.ready .cup-holder').count()==2
    assert page.locator('.ready .piece').count()==0
    click('scout')
    assert page.locator('.level-picker button').count()==5
    click('close')
    go('tests')
    page.select_option('#test-model','full-17')
    click('model-example','full-17')
    assert '76.95%' in page.locator('.policy-example .bars').inner_text()
    assert '16.90%' in page.locator('.policy-example .bars').inner_text()
    click('example',18)
    assert '99.22%' in page.locator('.policy-example .bars').inner_text()
    click('policy-help')
    assert '3,072,000' in page.locator('dialog').inner_text()
    assert '89.06%' in page.locator('dialog').inner_text()
    assert '97.38%' in page.locator('dialog').inner_text()
    page.keyboard.press('Escape')
    reference=json.loads(Path('results/policy_examples.json').read_text())
    for mid,row in reference['models'].items():
        actual=page.evaluate("""([id,hand,histories])=>({
          opening:DiceBelief.openingHabit(id),
          decisions:histories.map(h=>Dice.infer(id,hand,h,1).probs)
        })""",[mid,reference['hand_faces'],reference['histories']])
        for k,x in row['opening'].items():assert abs(x-actual['opening'][k])<5e-6,(mid,k)
        for expected,computed in zip(row['decisions'],actual['decisions']):
            assert len(computed)==61 and max(abs(x-y) for x,y in zip(expected,computed))<5e-6,mid
    print('opening and both histories match PyTorch for',len(reference['models']),'policies')
    for h in ['last','two']:
        if page.locator('dialog[open]').count():click('close')
        page.select_option('#test-model',h+'-17')
        click('model-example',h+'-17')
        ranking=page.locator('.policy-example .bars').inner_text()
        click('example',17);assert ranking==page.locator('.policy-example .bars').inner_text()
        click('example',18);assert ranking==page.locator('.policy-example .bars').inner_text()
    click('close')
    page.locator('[data-dive=play]').click()
    page.wait_for_selector('.ready .home-cup')
    box=page.locator('.ready .home-cup').bounding_box()
    x,y=box['x']+box['width']/2,box['y']+box['height']/2
    page.mouse.move(x,y);page.mouse.down()
    page.mouse.move(x+70,y,steps=3)
    page.wait_for_timeout(895)
    assert page.locator('.felt.shaking').is_visible()
    assert page.locator('.felt').evaluate("e=>parseFloat(e.style.getPropertyValue('--drag'))")>20
    page.mouse.up()
    page.wait_for_selector('.felt.lifting .mine .cube')
    assert page.locator('.felt .mine .cube').count()==5
    def human_turn():
        page.wait_for_selector('.felt.bids')
        page.wait_for_selector('[data-cmd=add]:enabled')
        assert page.locator('.felt .away-cup').count()==1
        assert page.locator('.felt .north .die').count()==0
        assert page.locator('.felt .mine .piece').count()==5
    human_turn()
    # Force the maximum possible bid. Only action 0 remains.
    while not page.locator('[data-cmd=add]').is_disabled():click('add')
    click('face',6);click('raise')
    page.wait_for_selector('.felt.opening .rival .cube')
    assert page.locator('.felt.opening .rival .cube').count()==5
    page.wait_for_selector('.felt.settled')
    assert page.locator('.felt .piece').count()==10
    assert page.locator('[data-cmd=review]').is_visible()
    assert page.locator('.rival .piece.d0').count()==0
    click('review');page.wait_for_timeout(100)
    page.select_option('#view','both')
    click('next')
    click('prev')
    click('demo');click('next')
    click('odds-help');click('close')
    with page.expect_download() as dl:click('export')
    assert dl.value.suggested_filename.endswith('.json')
    real=json.loads(dl.value.path().read_text())
    assert len(real['hands'])==2 and real['done']
    go('play')
    click('new');human_turn()
    assert page.locator('.choice.disabled').count()==0
    action=page.locator('[data-cmd=face][data-arg="1"]')
    if action.is_disabled():click("add")
    click('face',1)
    if not page.locator('.wild.off').count():assert page.locator('.wild.caution').count()==1
    assert page.locator('.local .piece.d1').count()==page.locator('.local .supports').count()
    click('raise')
    page.wait_for_selector(".felt.opening, .felt.settled, [data-cmd=challenge]:enabled")
    assert page.locator('.wild.off').count()==1
    if page.locator('[data-cmd=challenge]:enabled').count():click('challenge')
    page.wait_for_selector('.felt.settled')
    go('train')
    for k in ['sps','entropy','policy_loss','value_loss','win_rate']:
        click('metric',k)
        assert page.locator('.graph').count()==1
    page.select_option('#run',index=1)
    go('tests')
    page.locator('.compare summary').click()
    page.select_option('.compare select[name=a]','full-17')
    page.select_option('.compare select[name=b]','response')
    page.select_option('.compare select[name=pairs]','1000')
    def sample():
        page.locator('.compare [type=submit]').click()
        page.locator('.simout b').wait_for(state='visible',timeout=30000)
        with page.expect_download() as dl:page.locator('.compare .tool').click()
        return json.loads(dl.value.path().read_text())
    a=sample()
    assert .27<a['results']['avg']<.37, a['results']
    assert len(a['deals'])==1000
    for row in a['deals']:
        for key in ['fst','snd']:
            h=row[key]['history']
            assert all(13<=z<=60 for z in h) and h==sorted(set(h))
            face=(h[-1]-1)%6+1
            wild=all(act%6!=1 for act in h)
            n=sum(v==face or (v==1 and wild) for hand in row['hands'] for v in hand)
            assert row[key]['winner']==(len(h)-int(n>=(h[-1]-1)//6+1))%2
    # Compare the readable sequence with the raw JSON from the same paired match.
    def check_deal(data, pair, seat, moves=False):
        deal=data['deals'][pair-1]
        game=deal['snd' if seat else 'fst']
        acts=game['history']+[0]
        name=lambda a:'开骰' if a==0 else f'叫 {(a-1)//6+1} 个 {(a-1)%6+1}'
        loc=page.locator
        assert loc('[data-trial-pair]').input_value()==str(pair)
        assert loc('[data-trial-seat]').input_value()==str(seat)
        assert ('观察模型获胜' if game['winner']==seat else '对手获胜') in loc('.trial-caption').text_content()
        assert loc('.trial-line > *').evaluate_all('nodes=>nodes.map(n=>n.lastChild.textContent)')==list(map(name,acts))
        assert loc('.trial-line button').evaluate_all('nodes=>nodes.map(n=>Number(n.dataset.step))')==list(range(seat,len(acts),2))
        if moves:
            for t in range(seat,len(acts),2):
                loc(f'.trial-line [data-step="{t}"]').click()
                assert loc('.trial-details div>b').first.text_content().endswith('实际'+name(acts[t]))
                loc('.trial-nm [data-nm=open]').click()
                assert list(map(int,loc('.nm-hand b').all_text_contents()))==deal['hands'][seat]
                assert ('上家'+name(acts[t-1]) if t else '本方先叫') in loc('.nm-model').text_content()
                assert '实战' in loc(f'tr[data-nm-id="{acts[t]}"]').text_content()
                page.keyboard.press('Escape')
    page.locator('.trial-open').click()
    check_deal(a,1,0,True)
    page.select_option('[data-trial-seat]','1')
    check_deal(a,1,1,True)
    page.locator('[data-delta="1"]').click()
    check_deal(a,2,1)
    page.locator('[data-trial-pair]').fill('1000')
    page.locator('[data-trial-pair]').press('Enter')
    check_deal(a,1000,1,True)
    assert page.locator('[data-delta="1"]').is_disabled()
    for width in [320,393,820,1440]:
        page.set_viewport_size({'width':width,'height':800})
        assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1')
    print('Local experiment moves, acting hand, roles and winner match downloaded data')

    assert a==sample()
    assert page.locator("#trial-view").is_hidden()
    print('matched repeats and valid scores',a['results'])
    page.select_option('.compare select[name=b]','0.5')
    assert .48<sample()['results']['avg']<.60
    if page.locator('.matrix').count():
        page.select_option('#test-model',index=2)
        snap('matrix')
        click('focus-model')
    for width,height in [(320,568),(393,852),(768,1024),(905,715),(1024,768),(1440,900)]:
        page.set_viewport_size({'width':width,'height':height})
        for where in ['play','replay','train','tests']:
            go(where)
            if where=='tests':page.locator('.compare summary').click()
            if width in (393,):snap(where+'-mobile')
            overflow=page.evaluate('document.documentElement.scrollWidth - window.innerWidth')
            assert overflow<=1, (width,where,'overflow',overflow)
    page.reload(wait_until='networkidle')
    go('replay')
    assert page.locator('#game-id option').count()>=3
    # Touch gestures, double taps, switched tabs and reduced motion.
    mobile=b.new_page(viewport={'width':393,'height':852},is_mobile=True,has_touch=True)
    mobile.set_default_timeout(4500)
    mobile.on('pageerror',lambda e:errs.append(str(e)))
    mobile.goto(url,wait_until='domcontentloaded')
    mobile.locator('[data-cmd=sound]').click()
    mobile.reload(wait_until='domcontentloaded')
    assert mobile.locator('[data-cmd=sound]').get_attribute('aria-pressed')=='false'
    mobile.locator('.home-cup').tap()
    mobile.touchscreen.tap(197,408)
    mobile.locator('.felt.shaking').wait_for()
    mobile.locator('nav a[href="#tests"]').click()
    mobile.wait_for_timeout(1650)
    mobile.locator('nav a[href="#play"]').click()
    mobile.locator('.felt.bids').wait_for()
    assert mobile.locator('.felt .south .piece').count()==5
    assert mobile.locator('.felt .north .die').count()==0
    mobile.locator('[data-cmd=history]').tap()
    assert mobile.locator('dialog[open] .log').count()==1
    assert mobile.locator('.moves li').count()<=1
    mobile.locator('[data-cmd=close]').tap()
    mobile.emulate_media(reduced_motion='reduce')
    mobile.reload(wait_until='domcontentloaded')
    mobile.locator('.cast').press('Enter')
    mobile.locator('.felt.bids').wait_for(timeout=1100)
    assert mobile.locator('.felt .away-cup').count()==1
    mobile.close()
    assert not errs,errs
    print('passed',page.locator('#game-id option').count(),'games',page.evaluate('LAB.models.length'),'model(s)')
    b.close()
