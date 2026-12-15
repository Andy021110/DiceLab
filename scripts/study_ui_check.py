"""Cross-check offline research decisions and import isolation against source game records."""
from pathlib import Path
import json,sqlite3,sys
from playwright.sync_api import sync_playwright
study=Path("research/DiceLab-Research/projects/switch-study")
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome')
 p=b.new_page(offline=True,viewport=dict(width=1320,height=920))
 p.set_default_timeout(7500)
 errs=[]
 p.on('pageerror',lambda e:errs.append(str(e)))
 p.goto(Path(sys.argv[1] if len(sys.argv)>1 else 'DiceLab.html').resolve().as_uri()+'#research')
 q=p.locator
 def validate(e,i):
    with sqlite3.connect((study/(e+'.sqlite')).resolve().as_uri()+'?mode=ro&immutable=1',uri=True) as db:
        r=json.loads(db.execute('select body from games where i=?',(i-1,)).fetchone()[0])
    print(e,i,r['actions'])
    assert q('[data-game-number]').input_value()==str(i)
    assert q('.rx-track li').evaluate_all('ls=>ls.map(b=>+b.dataset.action)')==r['actions']
    assert q('.rx-own').evaluate_all('ls=>ls.map(b=>+b.dataset.action)') == r['actions'][r['seat']::2]
    assert q('.rx-track strong').all_text_contents()==['开骰' if not a else f'叫 {(a+5)//6} 个 {(a-1)%6+1}' for a in r['actions']]
    assert ('胜' in q('.rx-log-context b').inner_text())==(r['winner']==0)
    assert '标签 '+str(r['tags'][0]) in q('.rx-plan').inner_text()
 validate('E0005',1)
 q('[data-skip]').click()
 validate('E0005',22)
 q('[data-pool]').select_option('mirror/1/3000')
 q('[data-log-version]').select_option('1')
 q('[data-game-number]').fill('1')
 q('[data-game-number]').press('Enter')
 validate('E0010',1)
 for w in (1320,930,393,320):
    p.set_viewport_size(dict(width=w,height=900))
    assert q('.rx-log').is_visible()
    print('width',w,p.evaluate("document.documentElement.scrollWidth"))
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
 data=json.loads((study/'report.json').read_text())
 data['experiments'][0]['hash']='1'*64
 q('[data-file]').set_input_files(dict(name='other.json',mimeType='application/json',buffer=json.dumps(data).encode()))
 q('.rx-log').wait_for(state='detached')
 assert q('.rx-chart').is_visible()
 assert not errs,errs
 print('trace checks passed')
 b.close()
