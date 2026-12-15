"""Exercise the actual offline coach UI and compare paired trials with a clean engine."""
from pathlib import Path
import sys, json
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
url=Path(sys.argv[1] if len(sys.argv)>1 else root/'教练训练成绩.html').resolve().as_uri()
if not url.endswith('html') or url.endswith(('index.html','DiceLab.html')):url+='#coaches'
with sync_playwright() as api:
    b=api.chromium.launch(channel='chrome')
    p=b.new_page(reduced_motion='reduce')
    p.set_default_timeout(6000)
    fail=[]
    p.on('pageerror',lambda e:fail.append(str(e)))
    p.goto(url)
    q=p.locator
    q('.cr').wait_for()
    for w,h in [(320,568),(393,852),(568,320),(886,770),(1440,900)]:
        p.set_viewport_size(dict(width=w,height=h))
        assert q('header nav a').count()==4 and q('#lab-nav a').count()==4
        assert q('.cr-card').count()==4
        for x in ('locked','all'):
            q('[data-phase="'+x+'"]').click()
            assert q('[data-cr-scores] .cr-scroll').count()==2
            key='coach-scout' if x=='locked' else 'new'
            val=p.evaluate("([id,k])=>CoachScores.rows[id][k].groups[0][0].toFixed(2)+'%'",[key,x])
            assert q('.cr-kpis strong').first.inner_text()==val
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
        for x in ('mask','shift'):
            q('[data-scene="'+x+'"]').click()
            assert q('.cr-plot polyline').count()==3
            assert not p.evaluate("()=>/undefined|NaN/.test(document.querySelector('.cr').innerText)")
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
    q('.cr-notes summary').last.click()
    with p.expect_download() as dl:q('[data-cr-download]').click()
    data=json.loads(dl.value.path().read_text())
    assert data['trials']==405504 and data['run']['episodes']==7372800
    assert data['holdout']==json.loads((root/'research/Coach-Holdout/scores.json').read_text())
    assert data['release']['deploy_v2'] and data['holdout']['trials']==225280
    assert data['rows']==json.loads((root/'research/Coaches/scores-v2.json').read_text())['main']['rows']
    q('.cr-hold summary').click()
    assert q('.cr-hold tbody tr').count()==12
    assert q('.cr-hold tbody td').first.inner_text()==f"{data['holdout']['rows']['v2']['all']['pct'][0]:.2f}%"
    assert '一代输了' in q('.cr-strip').first.inner_text()
    assert '二代赢了' in q('.cr-strip').last.inner_text()
    assert data['run']['sha256']==p.evaluate('CoachRun.sha256')
    q('[data-cr-trust]').click()
    q('#pr-opp').wait_for()
    assert q('#pr-opp').input_value()=='trust' and not q('.pr-results').count()
    q('header nav [href="#tests"]').click()
    q('.pr-link [href="#coaches"]').click()
    q('.cr a[href="#arena"]').click()
    p.evaluate("location.hash='research'")
    q('[data-file]').set_input_files(root/'research/Coaches/mcp-example.json')
    p.wait_for_function("document.querySelector('[data-summary]')?.innerText.includes('400 /')")
    for t in json.loads((root/'research/Coaches/mcp-example.json').read_text())['experiments']:
        q('[data-pool]').select_option(t['scenario']+'/1/100')
        label=p.evaluate("id=>CoachTable.name(id)",t['scenario'])
        assert label in q('[data-title]').inner_text() and str(t['wins']) in q('.rx-scores').inner_text()
    q('header nav [href="#arena"]').click()
    q('#pr-opp').wait_for()
    assert q('option[value^="coach-"]').count()==5
    assert p.evaluate("CoachLab.start('coach-read').revision===2 && CoachLab.start('coach-scout').revision===2")
    for role in sorted(p.evaluate('CoachLab.list'),key=lambda r:r['id']=='coach-net'):
        id=role['id']
        q('#pr-opp').select_option(id)
        q('[data-pr=run]').click()
        q('.pr-wins').wait_for()
        t=p.evaluate("JSON.parse(localStorage.getItem('diceLab.practice.v1')).trials[0]")
        assert t['opp']==id and len(t['rows'])==100 and t['wins']==sum(x['won'] for x in t['rows'])
        assert p.evaluate("id=>CoachLab.start(id).games",id)==0
        assert all(t['rows'][i]['coachPlan']==t['rows'][i+1]['coachPlan'] for i in range(0,100,2))
        if id=='coach-scout':assert len({r['coachPlan'] for r in t['rows'][32:]})==1
        if id in ['coach-scout','coach-read','coach-peak']:
            assert 'lo' not in t and '95%' not in q('.pr-math').text_content()
        assert t['rows']==p.evaluate("async t=>(await CoachEngine.duel(t.card,t.opp,{seed:t.seed})).rows",t)
        q('[data-pr=probe]').click()
        assert role['name'] in q('#modal').inner_text()
        p.keyboard.press('Escape')
        if id!='coach-net':q('[data-pr=edit]').click()
    q('[data-pr=table]').click()
    q('[data-nm-state=rule]').wait_for()
    assert '锐锋' in q('.opponent').inner_text()
    q('[data-restore]').click()
    q('[data-nm-state=coach]').wait_for()
    assert not fail,fail
    print('PASS offline report, switches, 5 sizes, data download, 5 x 100 paired trials, coach memory isolation, live recipe.')
    b.close()
