"""Transfer a real frozen browser strategy to the local league and read the scores back.

Run from DiceLab with Playwright, Chrome and system python3. No user profile,
clipboard, studio projects or live seasons are modified.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
import json
import subprocess

root=Path(__file__).resolve().parents[1]
url=(root/'DiceLab.html').as_uri()

def local_season(card, temp):
    target=temp/'first-test'
    subprocess.run(['python3','-B','-c',"""
from pathlib import Path
import league,sys
target,card=map(Path,sys.argv[1:])
league.start(target,[],[card],100,None)
r=league.season.verify(target,True)
assert r['rows'][0]['games']==200
""",str(target),str(card)],cwd=root/'research/League',check=True,timeout=130)
    return target/'standings.json'

def check(browser,width,height,temp):
    page=browser.new_page(offline=True,viewport=dict(width=width,height=height), reduced_motion='reduce')
    page.set_default_timeout(6000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    # Exercise copy recovery without writing to the OS clipboard.
    page.add_init_script("""Object.defineProperty(navigator,'clipboard',{value:undefined})""")
    sel=page.locator
    choose=lambda n:sel('[data-pr="'+n+'"]').click()
    page.goto((root/'教我玩一局.html').as_uri())
    sel('.first-game').wait_for()
    sel('nav a[href="#arena"]').click()
    choose('run')
    sel('.pr-wins').wait_for()
    if width<881:
        choose('why')
        assert sel('.pr-proof').evaluate('e=>e.getBoundingClientRect().top<innerHeight')
    choose('save')
    with page.expect_download() as event:
        choose('freeze')
    path=temp/'card.json'
    event.value.save_as(path)
    assert json.loads(path.read_text())['card']=={'bid':19,'only':True,'threshold':.5}
    choose('back')
    choose('table')
    host=sel('.nm-turn')
    host.wait_for()
    choice=host.get_attribute('data-nm-action')
    assert choice in ('0','19')
    assert host.locator('strong').inner_text()==('叫 4 个 1' if choice=='19' else '开骰')
    assert '第 1 版' in host.text_content()
    host.locator('.nm-main').click()
    sel('#modal [data-apply]').click()
    checked=sel('#actions .nm-confirm')
    assert checked.get_attribute('data-cmd')==('raise' if choice=='19' else 'challenge')
    assert host.get_attribute('data-nm-action')==choice
    page.wait_for_timeout(280)
    assert checked.is_visible()
    sel('nav a[href="#arena"]').click()
    choose('table')
    sel('#modal .ra-button').click()
    assert host.get_attribute('data-nm-action')==choice
    host.locator('.nm-main').click()
    sel('#modal [data-restore]').click()
    sel('.nm-turn [data-nm="open"]').first.wait_for()
    assert not sel('.nm-turn [data-info]').count()
    print(width,'Preselection, unfinished hand and default advice passed')
    page.goto(url+'#connect')
    sel('[data-copy]').click()
    page.wait_for_function("document.querySelector('.cp-msg').textContent.includes('选中')")
    assert sel('textarea').evaluate("e=>e.selectionStart===0&&e.selectionEnd===e.value.length&&e.value.includes('100')&&e.value.includes('实战赛')")
    page.goto(url+'#season')
    assert 'demo-02' in sel('.pr-board-head h2').inner_text()
    sel('[data-season="0"]').click()
    assert 'demo-01' in sel('.pr-board-head h2').inner_text()
    upload=sel('.comp input[type=file]')
    upload.set_input_files(path)
    sel('.comp .pr-error').wait_for()
    assert 'demo-01' in sel('.pr-board-head h2').inner_text()
    board=local_season(path,temp) if width>1000 else temp/'first-test/standings.json'
    upload.set_input_files(board)
    sel('[data-season="2"]').wait_for()
    assert 'first-test' in sel('.pr-board-head h2').inner_text()
    wins=json.loads(board.read_text())['rows'][0]['wins']
    assert f'{wins} 胜 / 200 局' in sel('.cp-rank summary').inner_text()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    assert not errors,errors
    print(width,'AI guide fallback, invalid and verified local league results passed.')
    page.close()

with TemporaryDirectory() as directory,sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome')
    try:
        for w,h in [(1440,900),(393,852),(320,568)]:
            check(browser,w,h,Path(directory).resolve())
    finally:
        browser.close()
