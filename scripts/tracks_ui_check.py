"""Validate track selection and instructions offline, without touching the user's clipboard."""
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'research/DiceLab-Research'))
import tracks

url=(root/'DiceLab.html').as_uri()
catalog=tracks.tracks()
text=(root/'PROMPTS.md').read_text()
assert len(catalog)==4 and len(set(t["id"] for t in catalog))==4
assert all('```text\n'+t['prompt']+'\n```' in text for t in catalog)
demo=json.loads(tracks.EXAMPLES.read_bytes())
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome')
    for width,height in [(320,568),(393,852),(768,920),(1280,820)]:
        p=browser.new_page(offline=True,reduced_motion='reduce',viewport=dict(width=width,height=height))
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.set_default_timeout(4500)
        p.add_init_script("""Object.defineProperty(navigator,'clipboard',{value:{
          writeText:async value=>{if(window.refuse)throw new Error('permission denied');window.copied=value}
        }})""")
        p.goto(url+'#arena')
        q=p.locator
        q('.pr-join').click()
        q('[data-copy]').wait_for()
        assert q('[data-track]').count()==4
        assert p.evaluate('DiceTracks.events')==catalog
        for t in catalog:
            q('[data-track="'+t['id']+'"]').click()
            assert p.url.endswith('#connect/'+t['id'])
            assert q('[data-title]').inner_text()==t['title']
            assert q('.trk textarea').input_value()==t['prompt']
            assert q('[data-track][aria-pressed=true]').count()==1
            assert q('.trk textarea').evaluate('(e)=>e.scrollHeight<=e.clientHeight+1')
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
            p.evaluate("window.refuse=false")
            q('[data-copy]').click()
            assert p.evaluate('window.copied')==t['prompt']
            assert '已复制' in q('.cp-msg').inner_text()
            p.evaluate("window.refuse=true")
            q('[data-copy]').click()
            assert '选中' in q('.cp-msg').inner_text()
            assert q('textarea').evaluate("e=>e.selectionStart===0 && e.selectionEnd===e.value.length")
            q('.trk-show summary').click()
            assert q('.trk-show article').count()==t['versions']
            for i,record in enumerate(demo[t['id']]):
                article=q('.trk-show article').nth(i).inner_text()
                assert f"赢 {record['wins']} / 100 局" in article
                assert all(x['move'] in article for x in record['sample']['actions'])
            q('.trk-show summary').click()
        p.reload()
        assert q('[data-title]').inner_text()==catalog[-1]['title']
        q('[data-cmd=guide]').click()
        assert q('.trk-help').get_attribute('open') is not None
        q('.trk-more [href="#rounds"]').click()
        q('.rr').wait_for()
        p.goto((root/'让AI参赛.html').as_uri())
        assert q('[data-title]').inner_text()==catalog[0]['title']
        if len(sys.argv)>1 and width==1280:
            p.goto(url+'#season')
            file=Path(sys.argv[1])
            q('input[type=file]').set_input_files(file)
            p.wait_for_function("document.querySelector('.pr-board-head h2').textContent.includes('研究赛')")
            d=json.loads(file.read_bytes())
            assert d['rows'][0]['track']=='research-adaptive'
            assert '边打边学' in q('.pr-board-head h2').inner_text()
            d['rows'][0]['mode']='static'
            q('input[type=file]').set_input_files(dict(name='invalid.json',mimeType='application/json',buffer=json.dumps(d).encode()))
            q('.pr-error').wait_for()
        assert not errors,errors
        p.close()
        print('OK',width,'4 prompts, copy + fallback, examples, deep links, navigation')
    browser.close()
