"""Use a temporary Chrome profile. Validate the actual bundled guided games and saved replays."""
from pathlib import Path
import json,sys
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
url=Path(sys.argv[1] if len(sys.argv)>1 else root/'DiceLab.html').resolve().as_uri()
with sync_playwright() as api:
    b=api.chromium.launch(channel='chrome')
    p=b.new_page(reduced_motion='reduce')
    p.set_default_timeout(8000)
    js=p.evaluate
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    q=p.locator
    click=lambda s:q(s).click()
    p.goto(url+'#coaches')
    q('.pk-top').wait_for()
    assert '84.15%' in q('.pk-report').inner_text()
    click('.pk-report summary')
    with p.expect_download() as ready:click('[data-pk-dl]')
    data=json.loads(ready.value.path().read_text())
    for k,f in [('field','field/scores'),('adaptation','adaptation'),('fresh','field/fresh/scores'),('history','field/history/scores')]:
        assert data[k]==json.loads((root/f'research/Coach-Peak/{f}.json').read_text())
    click('.pk-report summary')
    for w,h in [(1360,900),(880,760),(390,844),(320,568)]:
        p.set_viewport_size(dict(width=w,height=h))
        js('window.scrollTo(0,0)')
        assert js('document.documentElement.scrollWidth<=innerWidth')
        if len(sys.argv)>2:p.screenshot(path=str(Path(sys.argv[2])/f'report-{w}.png'))
    for k,(w,h) in zip([50,15,69],[(390,844),(1360,900),(320,568)]):
        p.set_viewport_size(dict(width=w,height=h))
        js("location.hash='coaches'")
        click(f'[data-ct-challenge="practice-{k}"]')
        q('.cast').wait_for()
        assert '最优跟练' in q('.level-badge').inner_text()
        click('.cast')
        for turn in range(25):
            p.wait_for_selector('.nm-main,[data-cmd=review]')
            if q('[data-cmd=review]').count():break
            assert '最优建议' in q('.nm-turn').inner_text()
            move=int(q('.nm-turn').get_attribute('data-nm-action'))
            assert q('.nm-confirm').get_attribute('data-cmd')==('raise' if move else 'challenge')
            if move:assert f'叫 {(move+5)//6} 个 {(move-1)%6+1}' in q('.nm-confirm').inner_text()
            if len(sys.argv)>2 and not turn:p.screenshot(path=str(Path(sys.argv[2])/f'game-{w}.png'))
            before=q('[data-cmd=history]').inner_text()
            click('.nm-main')
            assert '按最优建议' in q('#modal').inner_text()
            click('[data-ct-fill]')
            assert q('[data-cmd=history]').inner_text()==before
            click('.nm-confirm')
        else:raise AssertionError('Too many turns')
        saved=js("""()=>{const g=JSON.parse(localStorage.getItem('diceLab.singleHand.v1'))[0];
          const h=g.history,me=g.seat,threshold=PerfectPractice.find(g.model).p;
          return {id:g.model,ok:[...h,0].every((a,i)=>i%2===me?
             a===PeakCoach.known(threshold,g.hands[me],h.slice(0,i))&&a===g.coachTrace[i].action:
             a===DiceTable.choose(2,g.hands[1-me],h.slice(0,i),threshold))}}""")
        assert saved==dict(id=f'practice-{k}',ok=True)
        assert js("CoachLab.start('coach-peak').games")==0
        click('[data-cmd=review]')
        q('.ct-recap').wait_for()
        p.reload()
        q('.ct-recap').wait_for()
    js("location.hash='play'")
    click('.level-key')
    click('.level-coach')
    click('.ct-perfect')
    assert '灰狼' in q('.opponent').inner_text()
    js("location.hash='coaches'")
    click('.pk-master button')
    assert '应变' in q('.opponent').inner_text()
    assert q('.level-badge').inner_text()=='大师'
    assert not errors,errors
    print('PASS 3 guided games, optimal decisions, manual confirmation, independent memory, replays, master selection, download and widths.')
    b.close()

