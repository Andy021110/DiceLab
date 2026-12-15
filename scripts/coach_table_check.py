"""Live coach checks in a clean Chrome profile. Run with the packaged HTML or web/index.html."""
import json
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
URL = Path(sys.argv[1] if len(sys.argv)>1 else ROOT/'DiceLab.html').resolve().as_uri()


def check(page):
    page.set_default_timeout(7000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(URL)
    def click(css):
        page.locator(css).click()
    def route(name):
        page.evaluate("hash=>location.hash=hash",name)
        page.wait_for_function("hash=>location.hash==='#'+hash",arg=name)
    def cmd(name,arg=None):
        click(f'button[data-cmd="{name}"]'+('' if arg is None else f'[data-arg="{arg}"]'))
    def choose_coach():
        click('.level-key')
        cmd('coaches')
    def saved():
        return page.evaluate("JSON.parse(localStorage.getItem('diceLab.singleHand.v1'))[0]")
    def games(id):
        return page.evaluate("id=>CoachLab.start(id).games",id)
    def geometry():
        assert page.evaluate("""()=>document.documentElement.scrollWidth<=innerWidth &&
           document.documentElement.scrollHeight<=innerHeight+2""")
        assert page.locator('header nav a').count()==4
    assert page.evaluate("LAB.models.length")==12
    roster=page.evaluate("CoachLab.list")
    assert any(row['id']=='coach-read' for row in roster)
    # Record the actual arguments crossing the game/coach boundary.
    page.evaluate("""()=>{
      window.calls=[];
      const base=window.CoachLab;
      window.CoachLab={...base};
      for(const key of ['choose','hint','learn'])CoachLab[key]=(...args)=>{
         calls.push([key,...structuredClone(args)]);
         return base[key](...args);
      };
    }""")
    for i,row in enumerate(roster):
        id=row['id']
        w,h=[(393,852),(1280,810),(568,320),(320,568)][i%4]
        page.set_viewport_size(dict(width=w,height=h))
        geometry()
        choose_coach()
        assert page.locator('.ct-roster button').count()==len(roster)
        cmd('pick-coach',id)
        assert row['name'] in page.locator('.opponent').inner_text()
        geometry()
        click('.cast')
        page.wait_for_selector('[data-nm-state=coach]')
        geometry()
        before=page.locator('[data-cmd=history]').inner_text()
        action=int(page.locator('.nm-turn').get_attribute('data-nm-action'))
        if i==0:
            route('coaches')
            page.wait_for_selector('#lab-nav [href="#tests"][aria-current="page"]')
            assert page.locator('#lab-nav a').count()==4
            assert page.locator('header nav [href="#tests"][aria-current="page"]').count()==1
            click('[data-ct-challenge="coach-scout"]')
            click('#modal a[href="#play"]')
            page.wait_for_selector('[data-nm-state=coach]')
            assert row['name'] in page.locator('.opponent').inner_text()
        click('.nm-main')
        click('[data-ct-fill]')
        assert page.locator('[data-cmd=history]').inner_text()==before and games(id)==0
        assert page.locator('.nm-confirm').get_attribute('data-cmd')==('raise' if action else 'challenge')
        click('.nm-confirm')
        page.wait_for_selector('.nm-main, [data-cmd=review]')
        if page.locator('.nm-main').count():
            cmd('challenge')
        page.wait_for_selector('[data-cmd=review]')
        assert games(id)==1
        g=saved()
        assert g['coach']['games']==0 and g['coach']['id']==id==g['model']
        assert len(g['coachTrace'])==len(g['history'])+1
        calls=page.evaluate("()=>calls.splice(0)")
        assert calls[-1]==['learn',g['coach'],1-g['seat'],g['history'],g['winner']!=g['seat']]
        for key,snap,hand,hist,*rest in calls[:-1]:
            assert snap==g['coach'] and hist==g['history'][:len(hist)]
            seat=g['seat'] if key=='hint' else 1-g['seat']
            assert hand==g['hands'][seat] and seat==len(hist)%2
            assert len(rest)==int(key=='choose')
        cmd('review')
        page.wait_for_selector('.ct-recap')
        assert '当时的示范' in page.locator('.ct-recap').inner_text()
        cmd('step',1-g['seat'])
        assert '出招频率' in page.locator('.ct-recap').inner_text()
        assert not page.locator('#branch > *').count()
        with page.expect_download() as dl:
            cmd('export')
        data=json.loads(dl.value.path().read_text())
        assert data['coach']==g['coach'] and data['decisions'][-1]['action']==0
        assert games(id)==1 and not page.evaluate("calls.length")
        route('play')
        cmd('lobby')
        if id=='coach-read':
            choose_coach()
            click('[data-ct-clear]')
            click('[data-ct-confirm]')
            assert games(id)==0 and saved()['coach']==g['coach']
    choose_coach()
    click('#modal [data-cmd=models]')
    assert page.locator('.level-picker button').count()==5
    cmd('difficulty',3)
    assert '赤狐' in page.locator('.opponent').inner_text()
    cmd('size',6)
    assert not page.locator('.level-key').count()
    cmd('size',2)
    choose_coach()
    click('#modal a[href="#coaches"]')
    click('[data-ct-challenge="coach-read"]')
    page.wait_for_selector('.ct-start')
    route('replay')
    page.reload()
    page.wait_for_selector('.ct-recap')
    # Practice trials use their own memory. The recipe can be put on the
    # live table and turned off again without replacing the chosen opponent.
    page.set_viewport_size(dict(width=393,height=852))
    route('arena')
    page.locator('#pr-opp').select_option('coach-read')
    click('[data-pr=run]')
    click('[data-pr=probe]')
    assert '识招' in page.locator('#modal').inner_text() and games('coach-read')==0
    click('#modal [data-cmd=close]')
    click('[data-pr=table]')
    page.wait_for_selector('[data-nm-state=rule]')
    assert '识招' in page.locator('.opponent').inner_text()
    click('.nm-main')
    click('#modal [data-restore]')
    page.wait_for_selector('[data-nm-state=coach]')
    assert not errors,errors
    print('PASS',len(roster),'live coaches, isolated hands, manual confirmation, memory, replay, export, navigation and ordinary tables.')


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome')
        check(browser.new_page(reduced_motion='reduce'))
        browser.close()
