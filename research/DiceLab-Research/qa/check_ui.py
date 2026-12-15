"""Check the actual DiceLab host and its offline entries, or a legacy host copy."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,shutil,subprocess,os
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
HOST=ROOT.parent/'DiceLab'
if not (HOST/'web/index.html').is_file():
    HOST=ROOT.parents[1]  # Full package stores the runner in DiceLab/research/DiceLab-Research.
os.environ['TMPDIR']=str(ROOT/'qa')
report=ROOT/'projects/switch-study/report.json'
data=json.loads(report.read_text())
with TemporaryDirectory(dir=ROOT/'qa') as tmp,sync_playwright() as pw:
    sandbox=Path(tmp)
    shots=sandbox if HOST==ROOT.parents[1] else ROOT/'qa'
    if 'window.DiceResearch.render(' in (HOST/'web/app.js').read_text():
        sources=[(w,HOST/'web/index.html') for w in (1280,390)]
        sources.extend((w,HOST/'DiceLab.html') for w in (1280,390,320,820))
        sources.extend([(1280,HOST/'实验结果.html'),(390,HOST/'自主研究.html')])
    else:
        shutil.copytree(HOST/'web',sandbox/'web')
        subprocess.run(['git','apply','--no-index','--check',str(ROOT/'host.patch')],cwd=sandbox,check=True)
        subprocess.run(['git','apply','--no-index',str(ROOT/'host.patch')],cwd=sandbox,check=True)
        for path in (ROOT/'web').iterdir():
            shutil.copy(path,sandbox/'web'/path.name)
        sources=[(w,sandbox/'web/index.html') for w in (1280,390)]
        sources.extend((w,ROOT/'自主研究 · 接入预览.html') for w in (1280,390,320,820))
    b=pw.chromium.launch(channel='chrome',headless=True)
    for w,src in sources:
        page=b.new_page(viewport={'width':w,'height':890},accept_downloads=True)
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_default_timeout(3600)
        page.goto(src.as_uri(),wait_until='networkidle')
        if src.name in ('index.html','DiceLab.html'):
            assert page.locator('body').get_attribute('data-screen')=='play'
        elif src.name=='实验结果.html':
            page.wait_for_selector('.evaluation')
            assert page.url.endswith('DiceLab.html#tests')
        else:
            page.wait_for_selector('.rx')
            assert page.url.endswith('#research')
        page.locator('nav a[href="#tests"]').click()
        page.wait_for_selector('a[href="#research"]')
        assert page.locator('a[href="#research"]').count()==1
        assert page.evaluate('document.body.scrollWidth<=innerWidth')
        if w==390:page.screenshot(path=str(shots/'entry.png'),clip={'x':0,'y':0,'width':390,'height':330})
        page.locator('a[href="#research"]').click()
        page.wait_for_selector('.rx')
        assert page.locator('header nav [aria-current]').inner_text().strip()=='实验室'
        assert page.locator('#lab-nav [aria-current]').inner_text().strip()=='自主研究'
        assert page.evaluate('document.body.scrollWidth<=innerWidth')
        if w in (390,1280):
            page.screenshot(path=str(shots/f'screen-{w}.png'),full_page=True)
        assert '54.50%' in page.locator('.rx-scores').inner_text()
        page.locator('.rx-chart').focus()
        page.keyboard.press('Home')
        assert '100 局' in page.locator('[data-at]').inner_text()
        page.locator('[data-dir="1"]').click()
        assert '200 局' in page.locator('[data-at]').inner_text()
        page.locator('[data-end]').click()
        page.locator('[data-mode="2"]').click()
        page.locator('[data-mode="1"]').click()
        page.locator('[data-mode="0"]').click()
        page.locator('[data-version="3"][data-group="2"]').click()
        assert '41.80%' in page.locator('.rx-scores').inner_text()
        page.locator('.rx-version summary').click()
        assert 'def decide' in page.locator('.rx-version pre').inner_text()
        page.locator('select[data-pool]').select_option(index=3)
        assert '双方学习' in page.locator('[data-title]').inner_text()
        page.locator('[data-cmd="guide"]').click()
        assert '自主研究' in page.locator('dialog').inner_text()
        page.keyboard.press('Escape')
        with page.expect_download() as down:
            page.locator('[data-export]').click()
        assert json.loads(Path(down.value.path()).read_text())==data
        page.locator('[data-file]').set_input_files({'name':'bad.json','mimeType':'application/json','buffer':b'{}'})
        page.wait_for_selector('.rx-alert')
        assert page.locator('.rx-scores').is_visible()
        page.locator('[data-file]').set_input_files(report)
        page.wait_for_selector('.rx-alert',state='hidden')
        assert '54.50%' in page.locator('.rx-scores').inner_text()
        for target in ['train','lens','replay','play','tests']:
            area='#lab-nav' if target in ('train','lens') else 'header nav'
            page.locator(f'{area} a[href="#{target}"]').click()
            page.wait_for_selector(f'body[data-screen="{target}"]')
        page.locator('a[href="#research"]').click()
        page.wait_for_selector('.rx')
        assert not errors,errors
        print(w,src.name,'PASS')
        page.close()
    b.close()
