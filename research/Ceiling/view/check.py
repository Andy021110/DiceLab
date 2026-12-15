from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome')
 p=b.new_page(reduced_motion='reduce',device_scale_factor=.75)
 p.set_default_timeout(3000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto((Path(__file__).resolve().parents[1]/'上限实验.html').as_uri())
 q=p.locator
 print(q('h3').inner_text(),q('#chance').inner_text())
 for w in [1440,320,390,820,1024]:
    p.set_viewport_size(dict(width=w,height=860))
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
 q('#dice select').nth(0).select_option("6")
 assert q('.cube').first.get_attribute('data-d')=='6'
 for mode in ['15','50','69','mix']:
    q('[data-mode="'+mode+'"]').click()
    for i in [0,1]:
        q('[data-seat="'+str(i)+'"]').click()
        for k in range(49):
            bs=q('[data-reply]')
            if not bs.count():break
            rates=bs.locator('small').all_inner_texts()
            assert abs(sum([float(r[:-1]) for r in rates])-100)<=0.1
            (q('[data-reply]:not([data-reply="0"])').first if q('[data-reply]:not([data-reply="0"])').count() else bs.first).click()
        print(mode,i,q('#step').inner_text()[-56:])
        q('#back').click()
        if q('#home').is_enabled():q('#home').click()
 q('#roll').click()
 assert p.evaluate("""()=>{let count=0;for(const mode of orders)for(const seat of [0,1])for(const r of db[mode].hands){replay(mode,Array.from(r.hand,Number),seat);count++}return count;}""")==2016
 assert not errors,errors
 print("PASS 2016 starting points")
 b.close()
