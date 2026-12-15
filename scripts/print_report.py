"""Build A4 report from the local interactive research page with Chrome."""
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome')
    page=browser.new_page(viewport=dict(width=1280,height=960))
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(Path('研究报告.html').resolve().as_uri(),wait_until='networkidle')
    for width in (320,393,768,960,1280):
        page.set_viewport_size({'width':width,'height':960})
        assert page.evaluate('document.documentElement.scrollWidth-window.innerWidth')<=1
    page.locator('button[data-sort="1"]').click()
    page.locator('button[data-sort="0"]').click()
    assert not errors,errors
    page.pdf(path='研究报告.pdf',format='A4',print_background=True)
    browser.close()
