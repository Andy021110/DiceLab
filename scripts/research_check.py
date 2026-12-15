"""Offline evidence checks. Run python scripts/research_check.py [web/index.html|DiceLab.html].

All expected numbers come from results/, independently of the page under test.
Playwright holds downloads in its temporary browser context and removes them on exit.
"""
import argparse
import csv
import io
import json
import math
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from statistics import fmean

from playwright.sync_api import Error, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'results'
HISTORY = {'full': '本局全部叫骰', 'two': '最近 2 次叫骰', 'last': '最近 1 次叫骰'}
RIVALS = {'prob': '概率型 · 50%', 'trust': '信任型 · 23%', 'skeptic': '怀疑型 · 69%',
          'random': '随机叫骰', 'blind': '不看手牌'}
EXTRA = {'patient': '补测 · 15%', 'skeptic': '补测 · 69%'}
METRICS = ('win_rate', 'entropy', 'policy_loss', 'value_loss', 'sps')


def source(key):
    return json.loads((RESULTS / (key + '.json')).read_text(encoding='utf-8'))


def fixed(x, digits=2):
    # JavaScript toFixed rounds ties in the exact binary value away from zero.
    return str(Decimal.from_float(x).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


def pct(x, digits=2):
    return fixed(x * 100, digits) + '%'


def signed(x, digits):
    return ('+' if x > 0 else '') + fixed(x, digits)


def as_text(v, metric):
    if metric == 'win_rate':
        return pct(v)
    if metric == 'sps':
        return f'{math.floor(v + .5):,}'
    return fixed(v, 3 if metric == 'entropy' else 4)


def download(page, selector, suffix='.json'):
    with page.expect_download() as event:
        page.locator(selector).click()
    file = event.value
    assert file.suggested_filename.endswith(suffix), file.suggested_filename
    data = file.path().read_text(encoding='utf-8-sig')
    return json.loads(data) if suffix == '.json' else data


def selected(page, selector):
    loc = page.locator(selector)
    assert loc.get_attribute('aria-pressed') == 'true', selector


def match_records(primary, distinct, models):
    names = {**RIVALS, **models}
    names.update({f'full-17-s{n}': f'本局全部叫骰 · 第 {n} 步' for n in (100, 400, 1200)})
    # Exclude the reference bot as focal player. Retain intermediate checkpoints
    # and model-vs-model tests in the archive, outside the 9 × 7 matrix.
    rows = [dict(r, opponent=names[r['opponent']]) for r in primary['matches']
            if r['model'] in names and r['model'] not in RIVALS]
    return rows + [dict(r, opponent=EXTRA[r['opponent']]) for r in distinct['matches']]


def check_matrix(page, rows, models):
    q = page.locator
    by_id = {(r['model'], r['opponent']): r for r in rows}
    opponents = list(RIVALS.values()) + list(EXTRA.values())
    cells = q('[data-evcell]').evaluate_all(
        'bs=>bs.map(b=>[b.dataset.mid,Number(b.dataset.evcell),b.textContent,b.title])')
    expected = {(m, j) for m in models for j in range(len(opponents))}
    assert len(cells) == len(expected) == 63 and {(m, j) for m, j, *_ in cells} == expected
    for model, col, text, title in cells:
        row = by_id[model, opponents[col]]
        assert text == fixed(100 * row['win'], 1), (model, col, text)
        assert all(pct(row[k]) in title for k in ('win', 'lo', 'hi')), title

    def details(model, opponent):
        r = by_id[model, opponent]
        assert q('#test-model').input_value() == model
        assert q('.ev-stat strong').inner_text() == opponent
        assert q('.ev-stat > b').inner_text() == pct(r['win'])
        ci = q('.ev-ci').inner_text()
        assert pct(r['lo']) in ci and pct(r['hi']) in ci, ci
        assert q('.ev-seats strong').all_inner_texts() == [pct(r[k]) for k in ('first', 'second')]
        assert q('.ev-duo b').all_inner_texts() == [f"{r['games']:,}", fixed(r['turns'])]
        assert q('tr.picked [data-vs]').get_attribute('data-vs') == opponent

    for model, col in [('last-29', 5), ('two-43', 3), ('full-17', 6)]:
        button = f'[data-mid="{model}"][data-evcell="{col}"]'
        q(button).click()
        selected(page, button)
        details(model, opponents[col])
    for step in [100,400,1200]:
        model=f'full-17-s{step}'
        q('#test-model').select_option(model)
        details(model,opponents[0])
    q('#test-model').select_option('full-17')
    focus = [r for r in rows if r['model'] == 'full-17']
    assert download(page, '[data-eout=rows]') == focus
    for descending in (True, False):
        q('.ev-rows [data-sort=win]').click()
        order = [r['opponent'] for r in sorted(focus, key=lambda r: r['win'], reverse=descending)]
        assert q('tbody [data-vs]').all_inner_texts() == order
    target = '本局全部叫骰 · 第 400 步'
    q(f'[data-vs="{target}"]').click()
    details('full-17', target)
    q('#test-model').select_option('last-43')
    details('last-43', opponents[0])

    q('[data-make]').click()
    assert q('.compare select[name=a]').input_value() == 'last-43'
    q('.compare select[name=pairs]').select_option('100')
    q('.compare [type=submit]').click()
    q('.simout b').wait_for(state='visible')
    run = download(page, '.compare .tool')
    assert run['a'] == 'last-43' and len(run['deals']) == 100
    wins = sum((d['fst']['winner'] == 0) + (d['snd']['winner'] == 1) for d in run['deals'])
    assert run['results']['avg'] == wins / 200
    assert download(page, '[data-eout=study]') == rows
    print(f'Matrix passed: {len(cells)} cells, {len(rows)} archive records, local trial kept separate')


def check_studies(page, primary, distinct):
    q = page.locator
    q('[data-study="1"]').click()
    for i, src in enumerate((primary, distinct)):
        q(f'[data-subgroup="{i}"]').click()
        assert download(page, '[data-eout=study]') == src
        assert str(src['test_seed']) in q('.ev-study').inner_text()
        for index, comparison in enumerate(('last', 'two')):
            stat = src['comparisons'][comparison if i else 'full_vs_' + comparison]
            values = (stat['per_seed'] + [stat['mean']] if i else
                      [r['difference'] for r in stat['per_seed']] + [stat['mean_difference']])
            block = q('.ev-forests > div').nth(index)
            lines = block.locator('.ev-forest:not(.key)')
            assert lines.count() == 4
            for j, triple in enumerate(values):
                row = lines.nth(j)
                assert row.locator(':scope > span').first.inner_text() == str((src['seeds'] + ['均值'])[j])
                parts = [signed(v * 100, 2) for v in triple]
                assert row.locator(':scope > span').last.text_content().strip() == (
                    f'{parts[0]} [{parts[1]}, {parts[2]}]'), (i, index, j, triple)

    probe = source('history_probe/summary')
    assert download(page, '[data-eout=probe]') == probe
    for i, seed in enumerate((17,29,43)):
        q(f'[data-probe="{i}"]').click()
        lines = q('.ev-intervention tbody tr').all()
        assert len(lines) == 5
        for line, raw in zip(lines, (x for x in probe['rows'] if x['seed']==seed)):
            cells = line.locator('td').all_inner_texts()
            assert cells[:3] == [pct(raw['scores'][k]) for k in ('full','two','last')]
            for cell, key in zip(cells[3:], ['full_minus_two','full_minus_last']):
                pieces = [signed(x*100, 2) for x in raw[key]]
                assert cell == f'{pieces[0]} [{pieces[1]}, {pieces[2]}]'

    q('[data-study="4"]').click()
    estimates = download(page, '[data-eout=study]')
    assert len(estimates)==9 and q('[data-res]').count()==9
    for key, d in estimates.items():
        assert d==source('response/'+key)
        row=q(f'[data-res="{key}"]')
        assert row.locator('div > b').inner_text()==pct(d['mean_win'])
        cells=row.locator(':scope > span').all_inner_texts()
        assert cells[1:]==[pct(d['responder_first']),pct(d['responder_second']),
                          pct(sum(d['mc_win'])/2),fixed(d['exploitability_lower_bound'],4)]
    q('[data-repeat="full-29"]').click()
    assert q('.compare select[name=a]').input_value()=='full-29'
    assert q('.compare select[name=b]').input_value()=='response'
    print('Frozen input probes and 9 targeted responses passed.')

    transfer = source('gpu/rule-eval')
    q('[data-study="2"]').click()
    assert download(page, '[data-eout=study]') == transfer
    rules = ['always', 'cancel', 'none']
    cases = {(r['rival'], r['train'], r['mode']): r for r in transfer['rows']}
    for index, rival in enumerate(('prob', 'patient', 'skeptic')):
        q(f'[data-rival="{index}"]').click()
        cells = q('.ev-transfer > div')
        assert cells.count() == 9 and q('.ev-transfer .same').count() == 3
        for j, cell in enumerate(cells.all()):
            r = cases[rival, rules[j // 3], rules[j % 3]]
            win, lo, hi = r['win']
            assert cell.locator('strong').inner_text() == pct(win), (index, j, win)
            assert cell.locator('span').inner_text() == f'[{pct(lo, 1)}, {pct(hi, 1)}]'
            assert cell.locator('small').inner_text().split() == ['先', pct(r['first'], 1), '后', pct(r['second'], 1)]
            assert ('same' in (cell.get_attribute('class') or '')) == (j // 3 == j % 3)

    crowd = source('multiplayer/summary')
    q('[data-study="3"]').click()
    assert download(page, '[data-eout=study]') == crowd
    for r in crowd['rows']:
        n = r['players']
        q(f'[data-crowd="{n - 3}"]').click()
        assert f"{r['games']:,}" in q('.ev-study').inner_text()
        lines = q('.ev-bots > div').all()[1:-1]
        assert len(lines) == n and abs(sum(r['involved']) - 2) < 1e-8
        for j, row in enumerate(lines):
            assert row.locator('b').inner_text().split() == [chr(65+j), pct(r['thresholds'][j], 0)]
            assert row.locator(':scope > div').all_inner_texts() == [
                signed(r['net'][j], 3), pct(r['involved'][j], 1)]
    print('Studies passed: 16 effect estimates with intervals, 27 transfer cells, 3–6 players')


def traces(models):
    result = {}
    for model in models:
        path = RESULTS / model / 'trace.jsonl'
        trace = []
        for line in path.read_text(encoding='utf-8').splitlines():
            row = json.loads(line)
            assert row['step'] == len(trace) + 1
            # The static build retains seven decimal places in the displayed log.
            trace.append({k: round(row[k], 7) if isinstance(row[k], float) else row[k]
                          for k in (*METRICS, 'episodes')})
        assert len(trace) == 3000, model
        result[model] = trace
    return result


def check_csv(page, metric, data):
    raw = download(page, '[data-cv-csv]', '.csv')
    seen = set()
    window = 1 if metric == 'win_rate' else 50
    for row in csv.DictReader(io.StringIO(raw)):
        h, step = row['series'], int(row['update'])
        ids = [name for name in data if name.startswith(h + '-')]
        assert row['run_ids'].split('|') == ids and len(ids) == int(row['n_runs']) == 3
        assert int(row['episodes']) == data[ids[0]][step - 1]['episodes']
        assert row['metric'] == metric and int(row['trailing_steps']) == window
        assert (h, step) not in seen
        seen.add((h, step))
        expected = [fmean(r[metric] for r in data[name][max(0, step-window):step]) for name in ids]
        for key, aggregate in [('min', min), ('mean', fmean), ('max', max)]:
            assert abs(float(row[key]) - aggregate(expected)) < 1e-7, (metric, h, step, key)
    steps = {t for t, row in enumerate(data['full-17'], 1) if row[metric] is not None}
    assert seen == {(h, t) for h in HISTORY for t in steps}
    return len(seen)


def check_training(page, models):
    q = page.locator
    data = traces(models)
    q('[data-study="0"]').click()
    q('[data-evmodel="two-29"]').click()
    q('[data-dive=lens]').click()
    q('.ln-profile').wait_for()
    selected(page, '[data-ln="tab:style"]')
    assert q('.ln-profile [data-field=m]').input_value() == 'two-29'
    q('nav a[href="#tests"]').click()
    assert q('#test-model').input_value() == 'two-29'
    q('[data-dive=train]').click()
    assert q('#run').input_value() == 'two-29'
    selected(page, '[data-cv-mode=single]')
    assert download(page, '[data-cmd=trace]')['trace'] == data['two-29']
    table = q('.cv-table tbody tr').evaluate_all(
        "rs => rs.map(r => [...r.cells].map(c => c.textContent.trim()))")
    ordered = sorted(data, key=lambda m: data[m][-1]['win_rate'], reverse=True)
    assert [r[0] for r in table] == [models[m] for m in ordered]
    for row, ident in zip(table, ordered):
        assert row[1:6] == [as_text(data[ident][-1][k], k) for k in METRICS], ident
    q('.cv-table [data-sort=entropy]').click()
    target = max(data, key=lambda m: data[m][-1]['entropy'])
    q('.cv-table [data-cmd=open-run]').first.click()
    assert q('#run').input_value() == target
    q('[data-cv-mode=history]').click()
    assert q('.cv-examples .cv-series').all_inner_texts() == list(HISTORY.values())
    assert q('.cv-visible').all_text_contents() == ['3 个 5 → 4 个 5 → 4 个 6', '4 个 5 → 4 个 6', '4 个 6']
    assert q('.cv-values .cv-series').all_inner_texts() == list(HISTORY.values())
    q('[data-cv-band]').check()
    assert q('.cv-plot path[opacity]').count() == 3
    exported = 0
    for metric in METRICS:
        q(f'[data-cmd=metric][data-arg="{metric}"]').click()
        assert q('.graph').count() == 1
        exported += check_csv(page, metric, data)
    q('[data-cmd=metric][data-arg=win_rate]').click()
    for key, step in [('Home', 1), ('ArrowRight', 100), ('End', 3000)]:
        q('.graph').press(key)
        assert int(q('.graph').get_attribute('aria-valuenow')) == step
        expected = [pct(sum(rows[step - 1]['win_rate'] for m, rows in data.items()
                            if m.startswith(h + '-')) / 3) for h in HISTORY]
        assert q('.cv-values b').all_inner_texts() == expected, step
    q('[data-cv-mode=seeds]').click()
    q('[data-cv-history]').select_option('last')
    q('[data-cv-time]').select_option('600')
    q('.graph').press('Home')
    assert q('.graph').get_attribute('aria-valuenow') == '2400'
    assert q('.cv-values b').all_inner_texts() == [
        pct(rows[2399]['win_rate']) for m, rows in data.items() if m.startswith('last-')]
    q('#run').select_option('full-43')
    q('[data-cmd=metric][data-arg=value_loss]').click()
    q('[data-cv-smooth]').uncheck()
    q('.graph').press('End')
    assert q('.cv-values b').inner_text() == as_text(data['full-43'][-1]['value_loss'], 'value_loss')
    q('.cv-method summary').click()
    q('.cv-method a[href="#tests"]').click()
    q('.matrix').wait_for()
    print(f'Training passed: 9 final rows, {exported:,} CSV points, JSON and navigation')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path, nargs='?', default=ROOT / 'DiceLab.html')
    path = parser.parse_args().path
    if not path.exists() and not path.is_absolute():
        path = ROOT / path
    if not path.is_file():
        parser.error(f'No such HTML file: {path}')
    primary, distinct = source('eval/summary'), source('distinct/summary')
    models = {f'{h}-{s}': f'{label} · {s}' for h, label in HISTORY.items() for s in primary['seeds']}
    rows = match_records(primary, distinct, models)
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel='chrome')
        except Error:
            browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 1360, 'height': 900}, accept_downloads=True)
        errors = []
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.set_default_timeout(7500)
        try:
            page.goto(path.resolve().as_uri() + '#tests', wait_until='domcontentloaded')
            page.locator('.matrix').wait_for()
            check_matrix(page, rows, models)
            check_studies(page, primary, distinct)
            check_training(page, models)
            page.locator('#test-model').select_option('two-29')
            page.locator('[data-dive="play"]').click()
            page.locator('.duel.ready .opponent').wait_for()
            assert page.locator('.opponent small').inner_text() == '普通'
            page.evaluate('''()=>{
              const original = window.Dice;
              window.inferred = [];
              window.Dice={...original,infer(...args){
                inferred.push(args[0]);
                return original.infer(...args);
              }};
            }''')
            page.emulate_media(reduced_motion='reduce')
            page.locator('.cast').click()
            page.locator('[data-cmd=add]:enabled').wait_for()
            assert page.evaluate('inferred[0]') == 'two-29'
            house=page.locator('.place.local .dice-row').get_attribute('aria-label')
            page.locator('nav a[href="#tests"]').click()
            page.locator('#test-model').select_option('last-43')
            page.locator('[data-dive="play"]').click()
            page.locator('dialog[open] a[href="#play"]').click()
            assert page.locator('.place.local .dice-row').get_attribute('aria-label')==house
            print('Selected opponent and unfinished hand preserved.')
            assert not errors, errors
        finally:
            if errors:
                print('Page errors:', errors)
            browser.close()
    print('Research checks passed:', path.name)


if __name__ == '__main__':
    main()

