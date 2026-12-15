"""First-time visitor smoke test. Run with Chrome + Playwright, no server or keys.

    python3 -B scripts/coach_ui_check.py [web/index.html|DiceLab.html]
"""
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
FOURS = dict(bid=19, threshold=.5, only=True)
NORMAL = dict(bid=None, threshold=.5, only=False)


def read_file(page, command):
    with page.expect_download() as save:
        page.locator(f'[data-pr="{command}"]').click()
    file = save.value
    assert file.suggested_filename.endswith('.json')
    data = json.loads(file.path().read_text(encoding='utf-8-sig'))
    if command == 'freeze':
        # Exercise the same validator that accepts the file for a real season.
        sys.path.insert(0,str(ROOT/'research'/'League'))
        from entries import parse_card
        with TemporaryDirectory() as folder:
            path=Path(folder)/'entry.json'
            file.save_as(path)
            assert parse_card(path)==data
    return data


def fit(page):
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), page.url


def tutorial(page, mobile):
    q = page.locator
    def press(sel):
        if mobile:
            q(sel).tap()
        else:
            q(sel).click()
    def how(k):
        press(f'[data-how="{k}"]')
        fit(page)
    for n in ([6] if mobile else range(2,7)):
        press(f'[data-cmd=size][data-arg="{n}"]')
        assert q('.ready .cup-holder').count() == n
        press('.start-lesson')
        page.wait_for_url('**#coach')
        how('two')
        assert '1' in q('.claim p').inner_text()
        assert q('[data-how=three]').is_visible() and not q('[data-how=call]').count()
        how('three')
        assert '3 个 5' in q('[data-how=call]').inner_text()
        how('call')
        assert '6 个 5' in q('.claim strong').inner_text()
        assert '开骰' in q('.lg-advice').inner_text()
        how('open')
        assert '赢' in q('.claim strong').inner_text() and '4 个 5' in q('.claim strong').inner_text()
        assert q('.first-game .piece').count() == 10
        how('again')
        how('raise')
        assert '输' in q('.claim strong').inner_text() and '4 个 5' in q('.claim strong').inner_text()
        if n != 6:
            press('.lg-close')
            page.wait_for_url('**#play')
            assert q(f'[data-cmd=size][data-arg="{n}"]').get_attribute('aria-pressed') == 'true'
    press('.lg-choices [href="#arena"]')
    page.wait_for_url('**#arena')
    q('.pr-start').wait_for()
    assert q('#pr-opp').input_value() == 'full-29'
    assert not q('[data-pr=records]').count()
    fit(page)


def audit(result):
    rows = result['rows']
    assert result['games'] == len(rows) == 100
    assert sum(row['won'] for row in rows) == result['wins']
    assert 0 <= result['lo'] <= result['rate'] <= result['hi'] <= 1
    for i, game in enumerate(rows):
        assert game['seat'] == i % 2
        hands = game['hands']
        if i%2:
            assert hands == rows[i-1]['hands']
        history = game['actions'][:-1]
        assert game['actions'][-1] == 0 and 13 <= history[0] <= history[-1] <= 60
        assert history == sorted(set(history))
        f = (history[-1]-1)%6+1
        wild = all(a%6!=1 for a in history)
        matches = sum(v==f or (wild and v==1) for hand in hands for v in hand)
        winner = (len(history) - int(matches >= (history[-1]+5)//6)) % 2
        assert game['count'] == matches and game['winner'] == winner
        assert game['won'] == (winner == game['seat'])


def proof(page,result):
    q = page.locator
    idx = int(re.search(r'第\s*(\d+)\s*局',q('.pr-proof-top h2').inner_text())[1])-1
    row = result['rows'][idx]
    expected = ['开骰' if not a else f'叫 {(a+5)//6} 个 {(a-1)%6+1}' for a in row['actions']]
    assert q('.pr-proof > .pr-sequence > span').evaluate_all('xs=>xs.map(x=>x.lastChild.textContent)') == expected
    faces = q('.pr-proof > .pr-shown .pr-hand div[aria-label]').evaluate_all('xs=>xs.map(x=>x.ariaLabel)')
    assert faces == ['、'.join(map(str,row['hands'][i])) for i in [row['seat'],1-row['seat']]]
    assert ('赢' in q('.pr-proof-top h2').inner_text()) == row['won']
    assert q('.pr-proof > .pr-lesson b').inner_text() == f"{row['count']} 个"
    return idx


def workflow(page,mobile):
    q=page.locator
    def click(k):
        selector=q(f'[data-pr="{k}"]')
        if mobile:
            selector.tap()
        else:
            selector.click()
    def wait_for(n):
        q('.pr-wins strong').wait_for()
        assert int(q('.pr-wins strong').inner_text()) == n
        fit(page)
    def read(n):
        wait_for(n)
        q('.pr-math summary').click()
        data=read_file(page,'raw')
        assert data['wins']==n
        audit(data)
        proof(page,data)
        return data
    click('run')
    first=read(84)
    assert first['card']==FOURS and first['habit']['challenged']==0
    for button in ('win','loss'):
        click(button)
        assert first['rows'][proof(page,first)]['won'] == (button=='win')
    click('switch')
    other=read(9)
    assert other['card']==FOURS and other['habit']['challenged']==48
    assert other['opp']=='probability' and first['opp']=='full-29'
    click('improve')
    assert q('#pr-opp').input_value()=='probability'
    click('run')
    improved=read(50)
    assert '双方各赢一次' in q('.pr-uncertain').inner_text()
    assert improved['card']==NORMAL and improved['v']==2
    for a,b,c in zip(first['rows'],other['rows'],improved['rows']):
        assert a['hands']==b['hands']==c['hands']
    idx=proof(page,improved)
    assert other['rows'][idx]['won']!=improved['rows'][idx]['won']
    assert improved['opp']==other['opp']
    q('.pr-pair summary').click()
    assert q('.pr-pair .pr-lesson').is_visible()
    assert q('.pr-alert').text_content()==''
    fit(page)
    if mobile:
        return
    click('save')
    frozen=read_file(page,'freeze')
    assert frozen==dict(schema='dicelab.card.1',version=2,frozen=True,name=frozen['name'],card=NORMAL)
    assert 0<len(frozen['name'])<=80
    page.reload()
    wait_for(50)
    click('records')
    assert q('.pr-run').count()==3
    assert '已定稿' in q('.pr-run').first.inner_text()
    q('[data-pr=view][data-index="1"]').click()
    assert read(84)==first
    click('edit')
    def say(message):
        q('[name=idea]').fill(message)
        q('.pr-idea button[type=submit]').click()
    for phrase in ('叫 2 个 7','看对手的暗骰'):
        say(phrase)
        assert q('.pr-alert').inner_text().strip()
        assert q('[name=idea]').input_value()==phrase
        assert '4 个 1' in q('.pr-recipe h2').inner_text()
    say('稳一点')
    assert '69%' in q('.pr-recipe').inner_text()
    say('开局先叫 3 个 6')
    assert '3 个 6' in q('.pr-recipe h2').inner_text()
    say('只喊四个一')
    assert '4 个 1' in q('.pr-recipe h2').inner_text()
    q('#pr-opp').select_option('v:2')
    click('run')
    duel=read(9)
    assert duel['v']==1 and duel['opponent']==NORMAL and duel['rows']==other['rows']
    click('edit')
    say('我没玩过，教我一局，再帮我想个打法')
    page.wait_for_url('**#coach')
    q('[data-how=three]').wait_for()


def main():
    target=Path(sys.argv[1] if len(sys.argv)>1 else 'DiceLab.html')
    if not target.is_file():
        target=ROOT/target
    url=target.resolve(strict=True).as_uri()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome')
        for w,h in ((1440,900),(393,852),(320,568)):
            mobile=w<500
            context=browser.new_context(offline=True,reduced_motion='reduce',accept_downloads=True,
                                        is_mobile=mobile,has_touch=mobile,viewport=dict(width=w,height=h))
            page=context.new_page()
            page.set_default_timeout(6500)
            errors=[]
            page.on('pageerror',lambda err:errors.append(str(err)))
            page.on('request',lambda req:errors.append(req.url) if req.url.startswith(('http:','https:')) else None)
            page.goto(url)
            tutorial(page,mobile)
            workflow(page,mobile)
            assert not errors,errors
            print(w,'x',h,'fresh offline lesson and practice checks passed')
            context.close()
        browser.close()


if __name__=='__main__':
    main()
