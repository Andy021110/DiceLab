"""Run with a fresh Chrome profile. Verify per-tier games against the calibrated roster."""
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
url = Path(sys.argv[1] if len(sys.argv)>1 else root/'DiceLab.html').resolve().as_uri()+'#play'
rows = json.loads((root/'research/Levels/scores.json').read_text())['rows']
names = ['入门','简单','普通','困难','大师']


def check(page):
    page.set_default_timeout(6000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(url)
    q=page.locator
    q('.level-key').wait_for()
    tiers=page.evaluate('DiceLevels.tiers')
    models=[model for tier in tiers for model in tier['members']]
    assert models[-1]=='coach-peak' and tiers[-1]['pick']=='coach-peak'
    assert models[:-1]==[r['id'] for r in rows]==[r['id'] for r in sorted(rows,key=lambda a:a['wins'])]
    assert len(set(r['games'] for r in rows))==1
    assert sorted(models)==page.evaluate('LAB.models.concat(CoachLab.list).map(m=>m.id).sort()')
    assert all(t['pick'] in t['members'] for t in tiers)
    picks=page.evaluate('DiceLevels.archivedPicks')
    assert picks[:-1]==[t['pick'] for t in tiers[:-1]] and picks[-1]=='coach-scout'
    peak=json.loads((root/'research/Coach-Peak/field/scores.json').read_text())
    assert peak['all']['gain']['lo']>0
    tournament=json.loads((root/'research/RoundRobin/scores.json').read_text())
    wins={(a,b):w for p in tournament['pairs'] for a,b,w in [
        (p['a'],p['b'],p['winsA']), (p['b'],p['a'],p['winsB'])]}
    assert all(wins[a,b]>wins[b,a] for i,a in enumerate(picks) for b in picks[:i])
    assert q('.level-badge').inner_text()=='普通'

    def open_picker(entry):
        q(entry).click()
        assert q('#dialog-title').inner_text()=='选择对手难度'
        assert q('.level-picker b').all_inner_texts()==names
        assert q('.level-picker [aria-pressed=true] b').inner_text()==q('.level-badge').inner_text()
        assert q('.level-picker button').all_inner_texts()==names
        assert q('.level-picker button').evaluate_all(
            "items=>items.map(b=>b.querySelectorAll('.lit').length)")==[1,2,3,4,5]

    def fit():
        assert q('#modal').evaluate("""e=>e.scrollWidth<=e.clientWidth+1 &&
            e.scrollHeight<=e.clientHeight+1 &&
            Array.from(e.querySelectorAll('button')).every(button=>{
              let r=button.getBoundingClientRect();
              return r.left>=0 && r.top>=0 && r.right<=innerWidth && r.bottom<=innerHeight
                && button.scrollWidth<=button.clientWidth+1
                && button.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2));
            })"""),page.viewport_size
    def score():
        return sum(map(int,q('.deck .score b').all_inner_texts()))
    def choose(n):
        q(f'.level-picker button[data-arg="{n}"]').click()
        q('.ready').wait_for()
        assert q('.level-badge').inner_text()==names[n-1]
        assert names[n-1]+'难度' in q('.opponent').get_attribute('aria-label')
        assert not q('dialog[open]').count()

    open_picker('.level-key')
    for width,height in [(1280,820),(320,568),(390,844),(568,320),(667,375),(844,390),(1024,768)]:
        page.set_viewport_size(dict(width=width,height=height))
        fit()
    page.keyboard.press('Escape')
    for i,tier in enumerate(tiers):
        open_picker('.opponent' if i%2==0 else '.level-key')
        choose(i+1)
        assert score()==0
        q('.cast').click()
        page.wait_for_selector('[data-cmd=raise]:enabled,[data-cmd=challenge]:enabled')
        assert q('.opponent').is_disabled()
        if q('[data-cmd=challenge]').is_disabled():
            q('[data-cmd=raise]').click()
            page.wait_for_selector('[data-cmd=challenge]:enabled,[data-cmd=review]')
        if q('[data-cmd=challenge]').count():
            q('[data-cmd=challenge]').click()
        q('[data-cmd=review]').wait_for()
        hand=page.evaluate("JSON.parse(localStorage.getItem('diceLab.singleHand.v1'))[0]")
        assert hand['model']==tier['pick'] and score()==1
        if i<4:
            q('[data-cmd=lobby]').click()
    open_picker('.opponent')
    choose(1)
    assert score()==1
    open_picker('.level-key')
    choose(5)
    assert score()==1
    page.reload()
    assert q('.level-badge').inner_text()=='大师'
    open_picker('.opponent')
    q('.level-coach').click()
    assert q('.ct-roster button').evaluate_all('list=>list.map(b=>b.dataset.arg)')==[
        m for m in models if m.startswith('coach-')]
    q('.ct-roster button').first.click()
    assert q('.level-badge').inner_text()=='困难'
    page.reload()
    assert q('.level-badge').inner_text()=='大师'
    open_picker('.level-key')
    choose(2)
    page.reload()
    assert q('.level-badge').inner_text()=='简单'
    q('[data-cmd=size][data-arg="4"]').click()
    assert not q('.level-key,.level-badge').count()
    q('[data-cmd=scout]').click()
    assert q('#dialog-title').inner_text()=='本桌玩家'
    page.keyboard.press('Escape')
    q('[data-cmd=size][data-arg="2"]').click()
    assert q('.level-badge').inner_text()=='简单'
    page.evaluate("localStorage.setItem('diceLab.difficulty.v1','0')")
    page.reload()
    assert q('.level-badge').inner_text()=='普通'
    assert not errors,errors
    print('PASS 16 historical ranks and live master, 5 actual games, scores, both selectors, 7 viewports, preference and multi-seat return.')


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome')
        try:
            check(browser.new_page(reduced_motion='reduce'))
        finally:
            browser.close()
