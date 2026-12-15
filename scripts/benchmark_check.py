"""Offline benchmark and live opponents. Optional second argument: 18x64 MCP report."""
import json
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = Path(sys.argv[1] if len(sys.argv)>1 else ROOT/'DiceLab.html').resolve().as_uri()


def check(p):
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.set_default_timeout(7000)
    p.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{writeText:async s=>window._copy=s}})")
    p.goto(URL+'#tests')
    q = p.locator
    def click(css):
        q(css).click()
    def go(where):
        p.evaluate("x=>location.hash=x", where)
    def width(w,h):
        p.set_viewport_size(dict(width=w,height=h))
        p.wait_for_timeout(70)
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), (w,h)
    def download(key):
        with p.expect_download() as wait:
            click('[data-bm='+key+']')
        return json.loads(wait.value.path().read_bytes())

    click('.pr-link [href="#benchmark"]')
    q('.bm-track').wait_for()
    assert q('header nav a').count()==q('#lab-nav a').count()==4
    assert q('[data-group]').count()==6
    results = download('export')
    assert results['sealed']['gamesPerVersion']==49152
    assert len(results['entries'])==18
    for w,h in ((320,568),(390,844),(812,375),(1380,900)):
        width(w,h)
    for key,group in results['groups'].items():
        click('[data-group='+key+']')
        assert q('[data-rival]').count()==4
        assert f"{group['focus']['current']:.2f}%" in q('.bm-plot .bm-stats').inner_text()
        for mode in ['windows','cumulative']+(['loss'] if key in 'AC' else []):
            click('[data-mode='+mode+']')
            click('[data-at="8"]')
            assert not q('.bm-chart [points*="NaN"]').count()
            assert '64' in q('.bm-readout').inner_text()
            if mode=='cumulative' and key in 'AC':
                assert f"{group['all']['oracle']:.2f}%" in q('.bm-readout').inner_text()
        click('.bm-details summary')
        assert q('.bm-details tbody tr').count()==9
        for rid in group['ids']:
            click('[data-rival='+rid+']')
            assert q('.bm-track button').count()==64
            assert q('.bm-path').count()==2
            assert results['entries'][rid]['name'] in q('[data-bm=play]').inner_text()
            assert p.evaluate("""id=>{
                const d=BenchScores.entries[id];
                return BenchEngine.series(id,d.exampleSeed).bits.join('')===d.exampleBits;
            }""",rid)
            click('[data-bm=play]')
            q('.cast').wait_for()
            assert results['entries'][rid]['name'] in q('.opponent').inner_text()
            click('.start-lesson[href="#benchmark"]')
            q('.bm-track').wait_for()
            click('[data-group='+key+']')
    click('[data-bm=wolf]')
    assert '第 21 局' in q('.bm-steps').inner_text()
    assert '1、1、1、1、6' in q('.bm-lesson').inner_text()
    assert '叫 6 个 1' in q('.bm-path').first.inner_text()
    assert '旧大师 赢' in q('.bm-path').last.inner_text()
    for w,h in ((390,844),(320,568),(1366,820)):
        width(w,h)
    click('[data-bm=prompt]')
    assert 'e-wolf' in p.evaluate('_copy') and 'games=4096' in p.evaluate('_copy')
    for count in (64,1024,16384):
        q('.bm-size select').select_option(str(count))
        assert not q('.bm-copy').count()
        click('[data-bm=prompt]')
        assert f'games={count}' in p.evaluate('_copy') and 'dry_run=true' in p.evaluate('_copy')
    first = download('trace')
    assert first['rows'][20]['current']['count']==3
    click('[data-bm=next]')
    click('[data-bm=lost]')
    assert '输' in q('.bm-path').first.inner_text()
    click('[data-bm=rerun]')
    q('.bm-replay-top').get_by_text('本机',exact=False).wait_for()
    second = download('trace')
    assert first['seed']!=second['seed'] and second['id']=='e-wolf'
    assert second==p.evaluate("t=>JSON.parse(JSON.stringify(BenchEngine.series(t.id,t.seed)))",second)
    assert download('export')==results
    assert p.evaluate("""()=>BenchEngine.roster.every(({id})=>{
        for(let j=0;j<64;j++){
          const s=CoachLab.start(id);
          if(!s.bench||s.games!==j)return false;
          const a=CoachLab.choose(s,[1,2,3,4,5],[],.4);
          if(!DiceTable.legal(2,[]).includes(a))return false;
          const p=CoachLab.probs(s,[1,2,3,4,5],[]);
          if(!p[a]||Math.abs(p.reduce((u,v)=>u+v)-1)>1e-9)return false;
          for(const u of [.01,.1,.27,.61,.99]){
            if(!p[CoachLab.choose(s,[1,2,3,4,5],[],u)])return false;
          }
          CoachLab.learn(s,0,[a],true);
        }
        return CoachLab.start(id).games===0;
    })""")
    click('[data-bm=play]')
    click('.cast')
    q('[data-nm-state=coach]').wait_for()
    assert '概率提示' in q('.nm-hd').inner_text()
    click('.nm-main')
    click('[data-ct-fill]')
    click('.nm-confirm')
    p.wait_for_selector('.nm-main, [data-cmd=review]')
    if q('.nm-main').count():
        click('[data-cmd=challenge]')
    q('[data-cmd=review]').wait_for()
    assert p.evaluate("BenchRoom.progress('e-wolf')===1 && BenchRoom.progress('e-veil')===0")
    click('[data-cmd=review]')
    q('.ct-recap').wait_for()
    go('play')
    click('[data-cmd=lobby]')
    click('.level-key')
    click('[data-cmd=coaches]')
    click('#modal [href="#benchmark"]')
    q('.bm-track').wait_for()
    if len(sys.argv)>2:
        go('research')
        q('[data-file]').set_input_files(Path(sys.argv[2]).resolve())
        q('[data-pool] option[value="e-wolf/1/64"]').wait_for(state='attached')
        for rid,d in results['entries'].items():
            q('[data-pool]').select_option(rid+'/1/64')
            assert d['name'] in q('[data-title]').inner_text()
        print('PASS 18 imported MCP scenarios')
    assert not errors,errors
    print('PASS 6 groups, 18 live selectors and opening series, 64-round resets, charts, paired replay, reroll, exports and practice.')


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome')
        check(browser.new_page(offline=True,reduced_motion='reduce'))
        browser.close()

