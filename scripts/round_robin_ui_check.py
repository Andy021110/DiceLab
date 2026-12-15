"""Check the archived tournament, including both views of all 120 matchups."""
import csv
import json
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright


BASE = Path(__file__).resolve().parents[1]
URL = Path(sys.argv[1] if len(sys.argv)>1 else BASE/'DiceLab.html').resolve().as_uri()+'#rounds'
scores = json.loads((BASE/'research/RoundRobin/scores.json').read_text())
benchmark = json.loads((BASE/'research/Levels/scores.json').read_text())


def check(page):
    problems=[]
    page.on('pageerror',lambda error:problems.append(str(error)))
    page.set_default_timeout(6500)
    page.goto(URL)
    q=page.locator
    q('.rr').wait_for()
    assert page.evaluate('RoundScores')==scores
    assert q('header nav a').count()==q('#lab-nav a').count()==4
    assert q('#lab-nav a[aria-current]').get_attribute('href')=='#tests'
    ids=[r['id'] for r in scores['rows']]
    assert len(set(ids))==16 and len(scores['pairs'])==120
    assert sum(r['wins'] for r in scores['rows'])==scores['total']==12000000
    assert scores['rows']==sorted(scores['rows'],key=lambda r:-r['wins'])
    original={r['id']:r['pct'] for r in benchmark['rows']}
    table=q('.rr-ranking tbody tr').evaluate_all("""rows=>rows.map(row=>[
        row.dataset.rrRow,...Array.from(row.querySelectorAll('.rr-compare b'),b=>parseFloat(b.textContent))
    ])""")
    assert len(table)==16
    for (row_id,rr,old),r in zip(table,scores['rows']):
        assert row_id==r['id'] and r['baselinePct']==original[row_id]
        assert abs(rr-r['pct'])<=.005001 and abs(old-r['baselinePct'])<=.005001

    # Count from the match archive, rather than reusing the renderer's transformation.
    directed={}
    for m in scores['pairs']:
        a,b,n=m['a'],m['b'],m['games']//2
        f,s=m['firstWinsA'],m['secondWinsA']
        assert f+s==m['winsA']==2*n-m['winsB']
        directed[a,b]=(f,s,n,m['loA'],m['hiA'])
        directed[b,a]=(n-s,n-f,n,100-m['hiA'],100-m['loA'])

    def picked():
        return tuple(q(f'[data-rr-side="{k}"]').input_value() for k in [0,1])

    group=page.evaluate('[...DiceLevels.archivedPicks].reverse()')
    assert picked()==tuple(group[:2])
    assert q('.rr-board button').count()==20
    assert all(sum(directed[a,b][:2])>directed[a,b][2] for i,a in enumerate(group) for b in group[i+1:])
    assert '50.97%' in q('.rr-calibration').inner_text()
    q('.rr-calibration button').click()
    assert picked()==('full-17','two-43')
    q('[data-rr-swap]').click()
    assert picked()==('two-43','full-17')
    q('[data-rr-mode=tiers]').click()
    assert picked()==tuple(group[:2])
    q('[data-rr-pair][aria-pressed=true]').press('ArrowDown')
    assert picked()==(group[2],group[1])
    q('[data-rr-side="1"]').select_option(group[2])
    assert picked()==(group[1],group[2])

    for w,h in [(320,568),(390,844),(568,320),(890,768),(1024,768),(1180,820),(1440,900)]:
        page.set_viewport_size({'width':w,'height':h})
        for mode,amount in [('tiers',20),('all',240)]:
            q(f'[data-rr-mode={mode}]').click()
            assert q('.rr-board button').count()==amount
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,mode)
            assert not q('.rr').evaluate("""e=>Array.from(e.querySelectorAll('button,.rr-ranking,.rr-inspect,.rr-scores'))
                .some(n=>n.offsetWidth && n.scrollWidth>n.clientWidth+1)"""),(w,mode)
            assert not q('.rr').evaluate("e=>/undefined|NaN/.test(e.innerText)")
        q('[data-rr-side="0"]').select_option(ids[-1])
        q('[data-rr-side="1"]').select_option(ids[-2])
        assert picked()==(ids[-1],ids[-2])
        assert q('[data-rr-pair][aria-pressed=true]').evaluate("""e=>{
            const r=e.getBoundingClientRect(),b=e.closest('.rr-board').getBoundingClientRect();
            return r.left>=b.left && r.right<=b.right+1 && r.top>=b.top && r.bottom<=b.bottom+1;
        }"""),w

    # Walk both orientations of every pair and verify seat inversion and displayed intervals.
    results=q('[data-rr-pair]').evaluate_all(r"""buttons=>buttons.map(button=>{
      button.click();
      const nums=sel=>Array.from(document.querySelectorAll(sel),
        x=>parseFloat(x.textContent.replaceAll(',','')));
      return [button.dataset.rrPair,+button.textContent,...nums('.rr-scores span'),
        ...nums('.rr-seat small'),...nums('.rr-seat b'),
        ...Array.from(document.querySelector('.rr-detail p').textContent.matchAll(/(\d+\.\d+)%/g),m=>+m[1])];
    })""")
    assert len(results)==len(directed)==240
    for match,shown,w,l,first,second,first_rate,second_rate,lo,hi in results:
        f,s,n,lower,upper=directed[tuple(match.split('/'))]
        assert (first,second,w,l)==(f,s,f+s,2*n-f-s),match
        assert abs(shown-100*w/(2*n))<=.050001
        for actual,expected in [(first_rate,100*f/n),(second_rate,100*s/n),(lo,lower),(hi,upper)]:
            assert abs(actual-expected)<=.005001,(actual,expected,match)

    cycle=q('.rr-links button').evaluate_all("ls=>ls.map(b=>b.dataset.rrLink.split('/'))")
    assert len(cycle)==3
    for i,(left,right) in enumerate(cycle):
        assert right==cycle[(i+1)%3][0] and sum(directed[left,right][:2])>directed[left,right][2]
        q('.rr-links button').nth(i).click()
        assert picked()==(left,right)
    q('[data-rr-jump]').click()
    q('[data-rr-opponent]').first.click()
    x,y=picked()
    assert x==ids[0] and sum(directed[x,y][:2])==min(sum(directed[x,z][:2]) for z in ids if z!=x)
    with page.expect_download() as download:
        q('[data-rr-export]').click()
    with download.value.path().open(encoding='utf-8-sig',newline='') as f:
        entries=list(csv.reader(f))[1:]
    assert len(entries)==120
    for line,m in zip(entries,scores['pairs']):
        assert (line[0],line[2],int(line[5]),int(line[6]))==(m['a'],m['b'],m['winsA'],m['winsB'])

    q('[data-rr-mode=tiers]').click()
    q('[data-rr-side="0"]').select_option('full-17')
    q('[data-rr-play="full-17"]').click()
    q('.ready .opponent').wait_for()
    assert '普通' in q('.opponent').inner_text()
    page.go_back()
    q('[data-rr-play="coach-scout"]').click()
    q('.ready .opponent').wait_for()
    assert '研判' in q('.opponent').inner_text()
    page.go_back()
    q('.rr [href="#connect"]').click()
    page.wait_for_url('**#connect')
    assert not problems,problems
    print('PASS 120 pairs in both directions, 5 tiers, 16 paired baselines, 7 sizes, cycle, CSV and live challenges.')


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome')
        try:
            check(browser.new_page(reduced_motion='reduce'))
        finally:
            browser.close()
