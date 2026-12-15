"""Offline Chrome checks for move advice. Run from the DiceLab directory.

    python scripts/next_move_ui_check.py [DiceLab.html|web/index.html]

The first five games use normal browser randomness. Two isolated games also
supply repeatable dice and an opening-policy draw for a hidden-hand comparison.
Neither model inference nor the game engine is replaced.
"""
import argparse
import csv
import io
import json
import math
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import sync_playwright

from check_values import ACTIONS, HAND, POLICY, WINS


ROOT = Path(__file__).resolve().parents[1]
DIALOG = '.nm-dialog[open]'


def move(a):
    return f'叫 {(a + 5) // 6} 个 {(a - 1) % 6 + 1}' if a else '开骰'


def legal(n, history):
    start = history[-1] if history else n * 6
    return ([0] if history else []) + list(range(start + 1, n * 30 + 1))


@contextmanager
def offline_page(browser, url, tab='play', deal=None):
    page = browser.new_page(viewport={'width': 1360, 'height': 900}, offline=True,
                            reduced_motion='reduce', accept_downloads=True)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_default_timeout(15000)
    if deal:
        # Only this file:// page gets a fixed opener, ten dice, then one
        # uniform for the real opponent policy. All other draws pass through.
        draws = [2**31, *(f - 1 for f in deal + HAND), 2**31]
        page.add_init_script("""{
          const draws = %s;
          const source = crypto.getRandomValues.bind(crypto);
          crypto.getRandomValues = function(array) {
            if (draws.length && array instanceof Uint32Array && array.length === 1) {
              array[0] = draws.shift();
              return array;
            }
            return source(array);
          };
        }""" % json.dumps(draws))
    try:
        page.goto(url + '#' + tab, wait_until='domcontentloaded')
        if deal:
            # Exact CSV equality requires the same search frontier. Allow the
            # real solver to finish this fixed position on slower machines.
            # Ordinary play and the five checks above keep the 3 s default.
            page.evaluate("""()=>{
              const base=MoveValues;
              window.evaluations=[];
              window.MoveValues={evaluate(input,progress){
                const seen={input:structuredClone(input)};
                evaluations.push(seen);
                const task=base.evaluate({...input,budgetMs:12000},progress);
                task.promise.then(result=>{seen.reason=result.reason;seen.nodes=result.nodes},()=>{});
                return task;
              }};
            }""")
        yield page
        assert not errors, errors
    finally:
        if errors:
            print('Page errors:', errors)
        page.close()


def fresh_turn(page, n):
    q = page.locator
    if n != 2:
        q(f'[data-cmd=size][data-arg="{n}"]').click()
    assert not q('.nm-turn').count()
    q('.home-cup').click()
    state = 'ready' if n == 2 else 'rule'
    host = q(f'.nm-turn[data-nm-state="{state}"]')
    host.wait_for()
    hand = q('.salon .local .piece').evaluate_all('els => els.map(el => el.querySelectorAll("i").length)')
    assert len(hand) == 5 and all(1 <= x <= 6 for x in hand)
    # The first human turn follows at most one public bid in a fresh profile.
    prior = q('.salon .claim .bid-icon')
    history = []
    if prior.count():
        count, face = map(int, prior.get_attribute('aria-label').split(' 个 '))
        history.append((count - 1) * 6 + face)
    assert q('[data-cmd=history] em').inner_text() == str(len(history))
    choice = int(host.get_attribute('data-nm-action'))
    assert choice in legal(n, history)
    assert q('.nm-main strong').inner_text() == move(choice)
    if n > 2:
        assert not history
        # Fixed multiplayer policy: maximize exact binomial support, then
        # take the smallest action number among ties.
        def support(a):
            face = (a - 1) % 6 + 1
            known = sum(x == face or x == 1 for x in hand)
            need = max(0, math.ceil(a / 6) - known)
            m, k = 5 * (n - 1), 1 if face == 1 else 2
            return sum(math.comb(m, j) * k**j * (6-k)**(m-j) for j in range(need, m + 1))
        assert choice == max(legal(n, []), key=support)
    return hand, history, choice


def preview_only(page, n, history, action):
    q = page.locator
    target = 'raise' if action else 'challenge'
    assert q(f'#actions [data-cmd={target}].nm-confirm:focus:enabled').count() == 1
    if action:
        count = int(q('.stepper strong').inner_text())
        face = int(q('.choices [aria-pressed=true]').get_attribute('data-arg'))
        assert (count - 1) * 6 + face == action
    assert not q(DIALOG).count() and q('.salon.bids').count() == 1
    assert q('[data-cmd=history] em').inner_text() == str(len(history))
    assert q('.salon .guest .away-cup').count() == n - 1
    assert not q('.salon .guest .piece, .salon .guest .cube, .salon .guest [data-up]').count()
    assert not page.evaluate("localStorage.getItem('diceLab.singleHand.v1')")


def check_live(page, n):
    q = page.locator
    hand, history, action = fresh_turn(page, n)
    q('.nm-hd [data-nm=quiet]').click()
    assert q('.nm-reopen').is_visible() and not q('.nm-card').count()
    q('.nm-reopen').click()
    q('.nm-options [data-nm=fill]').click()
    preview_only(page, n, history, action)
    q('.nm-main').click()
    assert [int(x) for x in q('.nm-hand b').all_inner_texts()] == hand
    assert q('.nm-summary strong').inner_text() == move(action)
    if n > 2:
        assert not q('.nm-dialog table, .nm-dialog [data-save], .nm-summary b').count()
        assert '50%' in q('.nm-model').inner_text()
    else:
        assert sorted(table_order(page)) == legal(n, history)
    q('.nm-dialog [data-quiet]').click()
    assert not q(DIALOG).count() and q('.nm-reopen').is_visible()
    q('.nm-reopen').click()
    q('.nm-main').click()
    q('.nm-summary [data-preselect]').click()
    preview_only(page, n, history, action)
    print(f'{n} players | legal preview only | {move(action)}')


def table_order(page):
    return page.locator('.nm-dialog [data-nm-id]').evaluate_all('rs => rs.map(r => +r.dataset.nmId)')


def csv_rows(page, history, actual=None):
    with page.expect_download() as event:
        page.locator('.nm-dialog [data-save]').click()
    artifact = event.value
    assert artifact.suggested_filename.endswith('.csv')
    data = io.StringIO(artifact.path().read_text(encoding='utf-8-sig'))
    rows = list(csv.DictReader(data))
    values = {}
    for row in rows:
        a = int(row['动作编号'])
        assert row['模型'] == 'full-17' and row['具体动作'] == move(a)
        assert row['本方骰子'] == ' '.join(map(str, HAND))
        assert row['之前的叫骰'] == ' → '.join(map(move, history))
        assert row['实际动作'] == (move(actual) if actual is not None else '')
        p, win, lo, hi = (float(row[k]) for k in ('模型选择概率', '预计胜率', '胜率下界', '胜率上界'))
        assert 0 <= p <= 1 and 0 <= lo <= win <= hi <= 1
        values[a] = p, win, lo, hi
    assert sorted(values) == legal(2, history) and len(rows) == len(values)
    assert math.isclose(sum(v[0] for v in values.values()), 1, abs_tol=1e-8)
    return values


def check_hidden(page, deal):
    q = page.locator
    hand, history, choice = fresh_turn(page, 2)
    assert hand == HAND and history == [17]
    q('.nm-main').click()
    values = csv_rows(page, history)
    calls=page.evaluate("evaluations")
    assert calls and all(c['input']==dict(model='full-17',hand=HAND,history=[17]) for c in calls), calls
    assert calls[0]['reason'] in ('precision','capacity'), calls
    assert sorted(table_order(page)) == legal(2, history)
    # Both preselection paths must leave the game uncommitted. Only the
    # explicit challenge click below may reveal the opponent's dice.
    for a in (60, 0):
        q(f'.nm-dialog tr[data-nm-id="{a}"] [data-preselect]').click()
        preview_only(page, 2, history, a)
        if a:
            q('.nm-main').click()
    q('#actions [data-cmd=challenge]').click()
    q('.salon.settled').wait_for()
    game = page.evaluate("JSON.parse(localStorage.getItem('diceLab.singleHand.v1'))[0]")
    assert game['hands'] == [deal, HAND] and game['history'] == history
    assert game['winner'] == (0 if 1 in deal else 1)
    return choice, values, calls[0]


def check_example(page, host, first, actual=None):
    q = page.locator
    root = q(host + '[data-nm-state=ready]')
    root.wait_for()
    assert root.get_attribute('data-nm-action') == '0'
    assert root.locator('.nm-pick strong').inner_text() == '开骰'
    assert root.locator('.nm-pick b').inner_text() == f'{WINS[first][0]:.2%}'
    root.locator('[data-nm=open]').click()
    assert not q('.nm-dialog [data-preselect]').count()
    assert [int(x) for x in q('.nm-hand b').all_inner_texts()] == HAND
    values = csv_rows(page, [first, 23, 24], actual)
    assert set(values) == set(ACTIONS)
    # Compare all 37 rows to the independent PyTorch reference values.
    for i, action in enumerate(ACTIONS):
        prob, win, _, _ = values[action]
        assert abs(prob - POLICY[first][i]) < 2e-6, (first, action, prob)
        assert abs(win - WINS[first][i]) < 2e-6, (first, action, win)
    for key, col in [('prob', 0), ('win', 1)]:
        button = q(f'.nm-dialog [data-sortby={key}]')
        button.click()
        assert button.get_attribute('aria-pressed') == 'true'
        order = table_order(page)
        assert sorted(order) == list(ACTIONS)
        nums = [values[a][col] for a in order]
        assert nums == sorted(nums, reverse=True)
        assert order[0] == (30 if first == 17 and key == 'prob' else 0)
    q('.nm-dialog [data-close]').click()
    return values


def check_research(page):
    q = page.locator
    for i, first in enumerate((17, 18)):
        group = 'AB'[i]
        check_example(page, f'.ln-next-slot[data-group={group}]', first)
        print(f'Lens {group} | {len(ACTIONS)} actions | sorting and CSV passed')
    q('nav a[href="#replay"]').click()
    for i, first in enumerate((17, 18)):
        q(f'[data-example="{i}"]').click()
        actual = 30 if not i else 0
        assert q('#progress').input_value() == '3'
        assert q('.rv-record .rv-stamp').text_content() == move(actual)
        check_example(page, '.rv-next', first, actual)
        q('#view').select_option('0')
        assert not q('.rv-next, .rv-current .piece, .br-view, [data-probe]').count()
        q('[data-watch]').click()
        q('[data-probe]').click()
        check_example(page, '.ln-next-slot[data-group=A]', first)
        q('nav a[href="#replay"]').click()
        q('.rv-moves [data-cmd=step]').last.click()
        assert q('.totals').is_visible() and not q('.rv-next').count()
        print(f'Replay {1118 if not i else 1219} | {move(actual)} | hidden view and lens transfer passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', nargs='?', type=Path, default=ROOT / 'DiceLab.html')
    path = parser.parse_args().path
    if not path.is_file():
        path = ROOT / path
    if not path.is_file():
        parser.error(f'No such HTML file: {path}')
    url = path.resolve().as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome')
        try:
            for n in range(2, 7):
                with offline_page(browser, url) as page:
                    check_live(page, n)
            # Same hand and public 3 × 5 bid. Swapping only the hidden dice
            # reverses the outcome without changing the recommendation.
            observations = []
            for deal in [[1, 2, 3, 4, 5], [2, 3, 4, 5, 6]]:
                with offline_page(browser, url, deal=deal) as page:
                    observations.append(check_hidden(page, deal))
            assert observations[0] == observations[1]
            print('Hidden-hand swap passed. Identical advice and CSV values, opposite winners.')
            with offline_page(browser, url, tab='lens') as page:
                check_research(page)
        finally:
            browser.close()
    print(f'Offline move UI checks passed for {path.name}')


if __name__ == '__main__':
    main()
