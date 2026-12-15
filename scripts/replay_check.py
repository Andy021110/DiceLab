"""Run python scripts/replay_check.py [DiceLab.html|web/index.html] from DiceLab.

The replay and observation checks use archived games and Python policy outputs,
independently of the browser bundle. For continuation sampling, only the frozen
policy probabilities are supplied by the browser. Downloads stay temporary.
"""
import argparse
import json
import math
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from statistics import mean, stdev

from playwright.sync_api import Error, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'results'
MODEL = 'full-17'
SEED, N, STRIDE = 20261215, 512, 48


def reference_cases():
    reference = json.loads((RESULTS / 'policy_examples.json').read_text(encoding='utf-8'))
    ids = reference['source_games']
    assert ids == [1118, 1219]
    examples = {}
    with (RESULTS / 'bluff' / MODEL / 'games.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if row['game'] in ids:
                row['hands'] = [[i for i, n in enumerate(h, 1) for _ in range(n)] for h in row['hands']]
                examples[row['game']] = row
                if len(examples) == len(ids):
                    break
    for i, game in enumerate(ids):
        row = examples[game]
        assert row['hands'][1] == reference['hand_faces']
        assert row['bids'][:3] == reference['histories'][i]
        yield i, row, reference['models'][MODEL]['decisions'][i]


def download(page, selector):
    with page.expect_download() as event:
        page.locator(selector).click()
    file = event.value
    assert file.suggested_filename.endswith('.json')
    return json.loads(file.path().read_text(encoding='utf-8-sig'))


def percent(x, digits=2):
    value = Decimal.from_float(x * 100).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    return f'{value}%'


def legal(prefix):
    return [0, *range(prefix[-1] + 1, 61)] if prefix else list(range(13, 61))


def settle(hands, bids):
    assert bids and 13 <= bids[0] <= bids[-1] <= 60
    assert all(a < b for a, b in zip(bids, bids[1:]))
    wild = not any(a % 6 == 1 for a in bids)
    face = (bids[-1] - 1) % 6 + 1
    hits = sum(d == face or wild and d == 1 for hand in hands for d in hand)
    return (len(bids) - int(hits >= math.ceil(bids[-1] / 6))) % 2, hits


def mulberry32(seed):
    mask = 2**32 - 1
    while True:
        seed = (seed + 0x6D2B79F5) & mask
        z = ((seed ^ (seed >> 15)) * (seed | 1)) & mask
        z = (z ^ (z + (z ^ (z >> 7)) * (z | 61))) & mask
        yield (z ^ (z >> 14)) / 2**32


def check_branch(page, case, game, step, draws, alternative=None):
    q = page.locator
    data = download(page, '[data-branch="export"]')
    prefix, actor = case['bids'][:step], step % 2
    assert data['step'] == step and data['actorSeat'] == actor and data['historyPrefix'] == prefix
    assert data['model']['id'] == MODEL and data['game']['hands'] == case['hands']
    assert data['game']['history'] == case['bids'] and data['legal'] == legal(prefix)
    assert data['sampling'].items() >= dict(generator='Mulberry32', seed=SEED, pairs=N, stride=STRIDE).items()
    decision = game['decisions'][step]
    assert data['policyProbabilities'] == decision['modelProbs']
    original = decision['action']
    others = sorted((a for a in legal(prefix) if a != original), key=lambda a: -decision['modelProbs'][a])
    option_ids = q('[data-branch=pick] option').evaluate_all('els => els.map(el => +el.value)')
    assert option_ids == others
    alternate = others[0] if alternative is None else alternative
    assert q('[data-branch=pick]').input_value() == str(alternate)
    assert [data[k]['action'] for k in 'AB'] == [original, alternate]

    outcomes, histories, samples = [], {}, []
    for key in 'AB':
        branch = data[key]
        assert len(branch['trials']) == N
        won = []
        for i, trial in enumerate(branch['trials']):
            seq = trial['actions']
            assert seq[0] == branch['action'] and seq[-1] == 0 and len(seq) <= STRIDE + 1
            winner, _ = settle(case['hands'], prefix + seq[:-1])
            assert winner == trial['winner']
            won.append(int(winner == actor))
            for k, action in enumerate(seq[1:]):
                path = tuple(prefix + seq[:k + 1])
                index = histories.setdefault(path, len(histories))
                samples.append((index, action, draws[i * STRIDE + k]))
        outcomes.append(won)
        assert sum(won) == branch['wins'] and mean(won) == branch['winRate']
        assert q(f'.br-{key} .br-rate b').inner_text() == percent(mean(won), 1)

    # Derive every sampled action again with matched uniforms. A challenge
    # ends its path without advancing the other branch's random stream.
    probs = page.evaluate("""([model, hands, paths]) => paths.map(h =>
        Dice.infer(model, hands[h.length % 2], h, h.length % 2).probs)""",
        [MODEL, case['hands'], list(histories)])
    for index, action, u in samples:
        row = probs[index]
        assert sum(row[:action]) <= u * sum(row) < sum(row[:action + 1])

    pairs = list(zip(*outcomes))
    diff = [b - a for a, b in pairs]
    paired = data['paired']
    counts = dict(onlyA=pairs.count((1, 0)), onlyB=pairs.count((0, 1)),
                  both=pairs.count((1, 1)), neither=pairs.count((0, 0)))
    assert counts == paired['counts']
    assert [int(v) for v in q('.br-pairs b').all_text_contents()] == list(counts.values())
    assert mean(diff) == paired['deltaBminusA']
    se = stdev(diff) / math.sqrt(N)
    assert math.isclose(se, paired['monteCarloSE'], abs_tol=1e-12)
    delta_text = ('+' if mean(diff) > 0 else '') + percent(mean(diff), 1)[:-1]
    assert q('.br-delta strong').inner_text().split()[0] == delta_text
    assert q('.br-delta b').inner_text() == percent(se)[:-1]
    return data


def check_view(page, case, expected):
    q = page.locator
    q('#view').select_option('0')
    assert q('.rv-current .rv-unknown .die.d0').count() == 5
    assert not q('.rv-current .piece, .rv-bar, .call-odds, [data-probe], .br-view').count()
    q('[data-watch]').click()
    assert q('#view').input_value() == 'moving'
    assert q('.rv-unknown .die.d0').count() == 5
    hand = q('.rv-current .piece').evaluate_all('els => els.map(el => el.querySelectorAll("i").length)')
    assert hand == case['hands'][1] and q('.rv-board .piece').count() == 5
    q('#view').select_option('both')
    assert q('.rv-board .piece').count() == 10
    q('#view').select_option('moving')
    game = download(page, '[data-cmd=export]')
    assert game['example'] == case['game'] and game['model'] == MODEL
    assert game['hands'] == case['hands'] and game['history'] == case['bids']
    assert [d['action'] for d in game['decisions']] == case['bids'] + [0]
    assert (game['winner'], game['count']) == settle(case['hands'], case['bids'])
    assert game['winner'] == case['winner']
    decision = game['decisions'][3]
    assert decision['seat'] == 1 and decision['actor'] == 'model'
    actual = decision['modelProbs']
    assert len(actual) == len(expected) == 61 and math.isclose(sum(actual), 1)
    assert max(abs(a - b) for a, b in zip(actual, expected)) < 2e-6
    assert int(q('.rv-bar.actual').get_attribute('data-move')) == decision['action']
    bars = q('.rv-bar').evaluate_all("""els => els.map(e =>
        [+e.dataset.move, e.querySelector('strong').textContent])""")
    assert sorted(a for a, _ in bars) == legal(case['bids'][:3])
    for a, text in bars:
        assert text == ('<0.01%' if 0 < expected[a] < .00005 else percent(expected[a])), (a, text)
    odds = decision['callWinProb']
    assert q('.call-odds b').all_text_contents() == [percent(odds[k], 1) for k in ('prior', 'posterior')]
    return game


def check_lens(page, case, game):
    q = page.locator
    q('[data-probe]').click()
    q('.ln-reading').wait_for()
    assert q('.ln-controls .ln-source').inner_text().startswith('复盘')
    data = download(page, '[data-ln=data]')
    assert data['kind'] == 'decision' and data['seat'] == 1 and data['target'] == 0
    a = data['A']
    assert a['model'] == MODEL and a['history'] == case['bids'][:3]
    assert a['legal'] == legal(a['history']) and a['hand'] == case['hands'][1]
    assert a['probs'] == game['decisions'][3]['modelProbs']
    assert a['value'] == game['decisions'][3]['modelValue']
    assert q('.ln-reading strong.ln-A').first.inner_text() == percent(a['probs'][0])
    assert not {'hands', 'winner', 'trials'}.intersection(data)
    q('nav a[href="#replay"]').click()
    q('.rv-guide').wait_for()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', nargs='?', type=Path, default=ROOT / 'DiceLab.html')
    path = parser.parse_args().path
    if not path.is_file():
        path = ROOT / path
    if not path.is_file():
        parser.error(f'No such HTML file: {path}')
    rng = mulberry32(SEED)
    draws = [next(rng) for _ in range(N * STRIDE)]
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel='chrome')
        except Error:
            browser = pw.chromium.launch()
        errors, checks = [], 0
        try:
            for i, case, expected in reference_cases():
                # Separate profiles keep downloads and the local game history isolated.
                page = browser.new_page(viewport={'width': 1360, 'height': 900}, accept_downloads=True)
                page.on('pageerror', lambda exc: errors.append(str(exc)))
                page.set_default_timeout(7500)
                q = page.locator
                page.goto(path.resolve().as_uri() + '#replay', wait_until='domcontentloaded')
                q(f'[data-example="{i}"]').click()
                assert q('#progress').input_value() == '3'
                game = check_view(page, case, expected)
                check_lens(page, case, game)
                for step in range(len(game['decisions'])):
                    q(f'.rv-moves [data-arg="{step}"]').click()
                    data = check_branch(page, case, game, step, draws)
                    checks += 1
                    if step == 3:
                        alternate = 29 if i == 0 else 30
                        q('[data-branch=pick]').select_option(str(alternate))
                        changed = check_branch(page, case, game, step, draws, alternate)
                        assert changed['A'] == data['A'] and changed['B'] != data['B']
                        checks += 1
                q('[data-cmd=next]').click()
                assert q('.totals>div').count() == 2 and q('.rv-board .piece').count() == 10
                assert q('.rv-board .hit').count() == game['count']
                assert q('.totals strong').nth(game['winner']).inner_text() == '+1 分'
                assert not q('.br-view, [data-probe], .rv-bar').count()
                page.close()
                print(f"Game {case['game']} passed. Step 4 model challenge probability {percent(expected[0])}")
            assert not errors, errors
        finally:
            if errors:
                print('Page errors:', errors)
            browser.close()
    print(f'Replay checks passed for {path.name}. {checks * N:,} paired trials verified.')


if __name__ == '__main__':
    main()
