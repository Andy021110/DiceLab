"""End-to-end offline checks for the static manual and its SDK captures."""
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
BASE=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT
api=ROOT/'research/DiceLab-Research/api'
catalog=json.loads((api/'tools.json').read_bytes())
examples=json.loads((api/'examples.json').read_bytes())
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome')
    for w,h in ((1380,920),(390,844),(320,600)):
        p=browser.new_page(offline=True,reduced_motion='reduce',viewport=dict(width=w,height=h))
        p.set_default_timeout(5000)
        p.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{writeText:async s=>window.copied=s}})")
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto((BASE/'MCP.html').as_uri())
        q=p.locator
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert p.evaluate("Array.from(document.links).every(a=>!a.getAttribute('href').startsWith('#') || document.getElementById(a.hash.slice(1)))")
        if len(sys.argv)>2:
            p.screenshot(path=str(Path(sys.argv[2])/('docs-'+str(w)+'.png')))
        for t in catalog['tools']:
            name=t['name']
            if w<850:
                q('#menu').click()
            q('nav [href="#'+name+'"]').click()
            d=q('#'+name+' + details')
            d.locator('summary').click()
            sel=d.locator('select')
            sel.select_option(label='输入 Schema')
            assert json.loads(d.locator('pre').text_content())==t['inputSchema']
            sel.select_option(index=1)
            expected=next(x for x in examples['calls'] if x['name']==name and not x['isError'])['structuredContent']
            assert json.loads(d.locator('pre').text_content())==expected
            d.locator('button').click()
            assert json.loads(p.evaluate('copied'))==expected
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            d.locator('summary').click()
        for key,parsed in [('examples',examples),('tools',catalog),('series-demo',json.loads((api/'series-demo.json').read_bytes()))]:
            with p.expect_download() as dl:
                q('[data-save="'+key+'"]').first.click()
            assert json.loads(dl.value.path().read_bytes())==parsed
        p.goto((BASE/'DiceLab.html').as_uri()+'#connect')
        with p.expect_popup() as popup:
            q('.trk-study [href="MCP.html"]').click()
        popup.value.locator('#run_series').wait_for()
        assert not errors,errors
        print('PASS',w,'all tool examples, schemas, copy, navigation and downloads')
        p.close()
    browser.close()
