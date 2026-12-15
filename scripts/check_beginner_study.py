"""Independent batches for the two built-in recipes. No persisted browser state.

By default verify docs/beginner-study.json. To recreate the log supply --write.
"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
out=root/'docs/beginner-study.json'
with sync_playwright() as pw:
    b=pw.chromium.launch(channel='chrome')
    p=b.new_page(offline=True)
    p.goto((root/'DiceLab.html').as_uri()+'#arena')
    p.locator('.pr-proposal').wait_for()
    results=p.evaluate("""async()=>{
      const E=CoachEngine, results=[];
      for(const [seed,games] of [[7129,100],[20261215,10000]]){
        let prior;
        for(const opponent of ['full-29','probability']){
          const table={seed,games,opponent};
          let before;
          for(const mode of ['fours','normal']){
            const t=await E.duel(E.presets[mode],opponent,{seed,games});
            const {rows,habit,...summary}=t;
            table[mode]={...summary,immediateChallenges:habit.challenged};
            if(!before)before=t;
            else table.effect=E.compare(before,t);
            if(!prior)prior=rows;
            else if(!rows.every((r,i)=>r.seat===prior[i].seat&&JSON.stringify(r.hands)===JSON.stringify(prior[i].hands)))throw Error('mismatched dice');
          }
          results.push(table);
        }
      }
      return results;
    }""")
    b.close()
for x in results:
    print(x['seed'],x['opponent'],x['fours']['wins'],x['normal']['wins'],x['effect'])
if '--write' in sys.argv:
    out.write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
else:
    assert json.loads(out.read_text())==results

