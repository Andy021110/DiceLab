"""Offline regression checks for the two-player move-value API.

    python scripts/check_values.py                       # Chrome + Playwright
    python scripts/check_values.py web/index.html         # unbundled build
    python -B scripts/check_values.py --recompute        # PyTorch, no browser

The two modes share fixed reference values. They can run in separate Python
environments. No generated file, network request or opponent's actual hand is
needed. The second mode verifies the references directly against final.pt.
"""
import argparse
import heapq
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
ACTIONS = (0, *range(25, 61))
HAND = [1, 2, 3, 4, 4]
# First three public bids in games 1118 and 1219. Each tuple is in ACTIONS
# order. PyTorch references are midpoints after at most 1e-8 unexpanded mass.
WINS = {
    17: (
        .6847955103, .0297991254, .3100512096, .5447208421, .5660523392, .3685123827, .3149391098,
        .0026421590, .0474422501, .0969364450, .2283011450, .0089655087, .0849541122,
        .0000289024, .0077072440, .0017863482, .0103155990, .0068354098, .0800158536,
        .0000030549, .0000011010, .0000012430, .0040277447, .0000416613, .0000379529,
        .0000006963, .0000000048, .0000000164, .0000001095, .0000024223, .0000000000,
        .0000000118, .0000000001, .0000000001, .0000000003, .0000000000, .0000000000,
    ),
    18: (
        .9496068922, .0011642822, .0164391735, .1574603566, .2845804393, .7493832027, .0470923541,
        .0000102471, .0018495301, .0041502684, .0456070138, .0000911536, .0451297568,
        .0000023357, .0000233129, .0000052873, .0000771458, .0000220279, .0354791147,
        .0000006753, .0000006417, .0000006520, .0000091886, .0000009804, .0000015112,
        .0000002846, .0000000037, .0000000037, .0000000198, .0000002384, .0000000000,
        .0000000273, .0000000002, .0000000001, .0000000003, .0000000000, .0000000000,
    ),
}
# Policy probabilities rounded to six places. All actions above 36 round to zero.
POLICY = {
    17: (.168986, .000081, .002018, .004337, .001459, .053453, .769525,
         0, .000011, 0, .000088, .000025, .000017) + (0,) * 24,
    18: (.992216, .000002, .000179, .000107, .000065, .007118, .000282,
         0, .000003, 0, .000016, .000001, .000011) + (0,) * 24,
}


def verify_values(first, probs, wins):
    assert len(probs) == len(wins) == len(ACTIONS) == 37
    # Float32 (PyTorch) and double (browser) need a separate numeric tolerance.
    # Search bounds describe truncation only, not the difference in arithmetic.
    for j, a in enumerate(ACTIONS):
        assert abs(probs[j] - POLICY[first][j]) < 2e-6, (first, a, probs[j])
        expected = WINS[first][j]
        assert abs(wins[j] - expected) < 2e-6, (first, a, wins[j], expected)
        assert f'{wins[j]:.2%}' == f'{expected:.2%}', (first, a, wins[j], expected)
    game, favourite, alternative = (1118, 30, 28) if first == 17 else (1219, 0, 29)
    assert ACTIONS[probs.index(max(probs))] == favourite
    assert sorted(ACTIONS, key=lambda a: -wins[ACTIONS.index(a)])[:2] == [0, alternative]
    print(f'{game} | 37 actions | policy {favourite} at {max(probs):.2%} | '
          f'challenge {wins[0]:.2%} | next best {alternative} at {wins[ACTIONS.index(alternative)]:.2%}')


def recompute():
    """Independent full-hand continuation tree. No JS or sampled rollouts."""
    sys.path.insert(0, str(ROOT))
    import numpy as np
    import torch
    from dicelab.bluff import HANDS, PRIOR, normalized_probs, support, wild_on
    from dicelab.policy import load_policy

    torch.set_num_threads(1)
    model = load_policy(ROOT / 'results/full-17/final.pt')
    own = np.bincount(HAND, minlength=7)[None, 1:]

    def policy(h):
        cards = own if len(h) % 2 else HANDS
        return normalized_probs(model, cards, [h] * len(cards), np.full(len(cards), len(h) % 2))

    def win_if_opened(h):
        q, f = divmod(h[-1] - 1, 6)
        held = support(HANDS + own, wild_on(h))[:, f] >= q + 1
        return ~held if len(h) % 2 else held

    def score(prefix, posterior):
        won, left = 0., 1.
        pending = [(-1., prefix, posterior)]
        while pending and left > 1e-8:
            _, h, weight = heapq.heappop(pending)
            prob = policy(h)
            opened = weight * prob[:, 0]
            won += opened[win_if_opened(h)].sum()
            left -= opened.sum()
            for action in range(h[-1] + 1, 61):
                part = weight * prob[:, action]
                mass = part.sum()
                if mass > 0:
                    heapq.heappush(pending, (-mass, h + (action,), part))
        assert abs(left + sum(item[0] for item in pending)) < 1e-10
        return won + .5 * left

    for first in WINS:
        h = (first, 23, 24)
        posterior = PRIOR * policy(())[:, first] * policy(h[:2])[:, h[2]]
        posterior /= posterior.sum()
        wins = [score(h + (a,), posterior) if a else posterior[win_if_opened(h)].sum()
                for a in ACTIONS]
        verify_values(first, policy(h)[0, list(ACTIONS)].tolist(), wins)


def check_rows(result, history):
    rows = result['rows']
    actions = [0, *range(history[-1] + 1, 61)] if history else list(range(13, 61))
    assert [r['action'] for r in rows] == actions
    assert abs(sum(r['prob'] for r in rows) - 1) < 1e-12
    for r in rows:
        assert 0 <= r['prob'] <= 1 and 0 <= r['lo'] <= r['win'] <= r['hi'] <= 1, r
        assert abs((r['lo'] + r['hi']) / 2 - r['win']) < 1e-12, r
        if r['action'] in (0, 60):
            assert r['lo'] == r['hi'], r
    assert abs(max(r['hi'] - r['lo'] for r in rows) - result['maxGap']) < 1e-12


def examples(page):
    jobs = [dict(model='full-17', hand=HAND, history=[f, 23, 24]) for f in WINS]
    runs = page.evaluate("""jobs=>Promise.all(jobs.map(async job=>{
      const {promise}=MoveValues.evaluate(job);
      const result=await promise;
      // Both hypotheses must receive identical public inputs in the second run.
      // A small budget can stop the solver on any continuation frontier.
      const coarse=await MoveValues.evaluate({...job,budgetMs:30}).promise;
      return {result,coarse};
    }))""", jobs)
    for job, pair in zip(jobs, runs):
        result, coarse = pair['result'], pair['coarse']
        history = job['history']
        check_rows(result, history)
        check_rows(coarse, history)
        assert result['complete'] and result['maxGap'] <= 1e-8
        rows = result['rows']
        for r, short in zip(rows, coarse['rows']):
            assert short['lo'] <= r['lo'] + 1e-12 and r['hi'] <= short['hi'] + 1e-12
            assert abs(short['prob'] - r['prob']) < 1e-12
        assert rows[0]['lo'] > max(r['hi'] for r in rows[1:])
        verify_values(history[0], [r['prob'] for r in rows], [r['win'] for r in rows])


def cross_model(page):
    # Rebuild the posterior from ordered throws, using the ordinary actor
    # (engine.js). The only possible reply to bid 60 is a challenge.
    report = page.evaluate("""async ()=>{
      const bag=new Map();
      for(let k=0;k<7776;k++){
        const roll=Array.from({length:5},(_,i)=>Math.floor(k/6**i)%6+1).sort().join('');
        bag.set(roll,(bag.get(roll)||0)+1);
      }
      let worst=0, policyError=0, count=0;
      for(const {id:model} of LAB.models){
        const wild=count%2===0;
        const history=wild?[17,58]:[13,39,58];
        const hand=wild?[1,1,1,1,1]:[5,5,5,5,5];
        let norm=0, truth=[0,0,0];
        const seat=history.length%2;
        for(const [s,n] of bag){
          const other=s.split('').map(Number), hands=[hand,other];
          let w=n;
          for(let t=1-seat;t<history.length;t+=2){
            w*=Dice.infer(model,other,history.slice(0,t),t%2).probs[history[t]];
          }
          const p=Dice.infer(model,other,[...history,59],1-seat).probs;
          norm+=w;
          truth[0]+=w*(Dice.count(hands,history)<10);
          truth[1]+=w*(p[0]*(Dice.count(hands,[...history,59])===10)
                       +p[60]*(Dice.count(hands,[...history,59,60])<10));
          truth[2]+=w*(Dice.count(hands,[...history,60])===10);
        }
        const result=await MoveValues.evaluate({model,hand,history}).promise;
        const policy=Dice.infer(model,hand,history,seat).probs;
        if(result.rows.map(r=>r.action).join()!=='0,59,60'||!(norm>0))throw Error(model);
        result.rows.forEach((r,i)=>{
          const exact=truth[i]/norm;
          if(r.lo>exact+1e-12 || r.hi<exact-1e-12)throw Error(model+' outside bounds');
          worst=Math.max(worst,Math.abs(r.win-exact));
          policyError=Math.max(policyError,Math.abs(policy[r.action]-r.prob));
        });
        count++;
      }
      return {count,worst,policyError,types:bag.size};
    }""")
    assert report['count'] == 12 and report['types'] == 252, report
    assert report['worst'] < 1e-8 and report['policyError'] < 1e-12, report
    print('Late-game checks:', report)


def limits(page):
    result, snapshots = page.evaluate("""async ()=>{
      const job={model:'full-17',hand:[1,2,3,4,4],history:[],budgetMs:200,tolerance:1e-10};
      const snapshots=[];
      const result=await MoveValues.evaluate(job,r=>snapshots.push(r.maxGap)).promise;
      return [result,snapshots];
    }""")
    check_rows(result, [])
    assert result['reason'] == 'time' and not result['complete'] and result['maxGap'] > 1e-10
    # Allow scheduling overhead; this is a deadline test, not a speed benchmark.
    assert 200 <= result['elapsedMs'] < 1800, result['elapsedMs']
    gaps = snapshots + [result['maxGap']]
    assert gaps == sorted(gaps, reverse=True)
    for fallback in (False, True):
        status = page.evaluate("""async fallback=>{
          const saved=window.Worker;
          try {
            if(fallback)window.Worker=undefined;
            const input={model:'full-17',hand:[1,2,3,5,6],history:[]};
            const a=MoveValues.evaluate(input);
            const b=MoveValues.evaluate({...input,history:[16,60]});
            a.cancel();
            let error='';
            try {await a.promise;} catch(e) {error=e.name;}
            const r=await b.promise;
            let rejected=0;
            for(const history of [[0],[12],[17,15],[13.1]]){
              try{await MoveValues.evaluate({...input,history}).promise;}catch{rejected++;}
            }
            return [error,rejected,r.rows];
          } finally {window.Worker=saved;}
        }""", fallback)
        assert status[:2] == ['AbortError', 4], status
        assert status[2] == [dict(action=0, prob=1, lo=1, hi=1, win=1)], status
    print('Opening deadline, concurrent cancellation, invalid bids and worker fallback passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', nargs='?', type=Path, default=ROOT / 'DiceLab.html')
    parser.add_argument('--recompute', action='store_true', help='verify fixed references with PyTorch only')
    args = parser.parse_args()
    if args.recompute:
        recompute()
        return
    from playwright.sync_api import sync_playwright

    path = args.path
    if not path.exists() and not path.is_absolute():
        path = ROOT / path
    if not path.is_file():
        parser.error(f'No such page: {path}')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome')
        try:
            page = browser.new_page(offline=True)
            errors = []
            page.on('pageerror', lambda exc: errors.append(str(exc)))
            page.goto(path.resolve().as_uri() + '#train', wait_until='domcontentloaded')
            assert page.evaluate("typeof window.MoveValues?.evaluate==='function'"), errors
            examples(page)
            cross_model(page)
            limits(page)
            assert not errors, errors
        finally:
            browser.close()
    print('Move values passed:', path.name)


if __name__ == '__main__':
    main()
