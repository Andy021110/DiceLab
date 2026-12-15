"""Check main and laboratory navigation in offline Chrome.

    python3 -B scripts/navigation_check.py [web/index.html|DiceLab.html]
"""
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
MAIN = {'play': '对战桌', 'arena': '我的打法', 'replay': '逐步回放', 'tests': '实验室'}
LAB = {'tests': '实验结果', 'lens': '策略观察台', 'train': '训练曲线', 'research': '自主研究'}
PARENTS = {'coach': 'play', 'connect': 'arena', 'season': 'arena'}
CONTENT = {
    'play': '.salon.ready', 'coach': '.first-game', 'arena': '.practice',
    'connect': '.comp textarea', 'season': '.pr-board-head', 'replay': '.rv',
    'tests': '.evaluation', 'lens': '.lens', 'train': '.cv', 'research': '.rx',
}
PRIMARY = 'header nav:not(#lab-nav)'
SECONDARY = '#lab-nav'


def check_links(page, group, labels, active):
    links = page.locator(group + ' a')
    expected = [(key, text, key == active) for key, text in labels.items()]
    actual = [(link.get_attribute('href').removeprefix('#'), link.inner_text().strip(),
               link.get_attribute('aria-current') in ('page', 'true')) for link in links.all()]
    assert actual == expected, (page.url, group, expected, actual)
    # A label may be in the DOM while clipped, covered by another tool or off screen.
    bad = links.evaluate_all("""nodes => nodes.filter((node, i) => {
        const box = node.getBoundingClientRect();
        const at = document.elementFromPoint(box.x+box.width/2, box.y+box.height/2);
        return box.left < -1 || box.right > innerWidth+1 || box.top < -1 ||
               box.bottom > innerHeight+1 || !node.contains(at) ||
               node.scrollWidth > node.clientWidth+1 ||
               nodes.slice(0, i).some(other => {
                   const r = other.getBoundingClientRect();
                   return Math.min(r.bottom, box.bottom)-Math.max(r.top, box.top)>1 &&
                          Math.min(r.right, box.right)-Math.max(r.left, box.left)>1;
               });
    }).map(node => node.hash)""")
    assert not bad, (page.url, group, 'clipped or obstructed links', bad)


def verify(page, route):
    page.locator(CONTENT[route]).wait_for(state='visible')
    lab = route in LAB
    active = 'tests' if lab else PARENTS.get(route, route)
    check_links(page, PRIMARY, MAIN, active)
    if lab:
        check_links(page, SECONDARY, LAB, route)
    else:
        assert not page.locator(SECONDARY + ' a:visible').count(), page.url
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), page.url


def run(browser, url, w, h):
    touch = w < 500
    context = browser.new_context(offline=True, reduced_motion='reduce',
                                  has_touch=touch, is_mobile=touch, viewport=dict(width=w, height=h))
    page = context.new_page()
    page.set_default_timeout(6500)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))

    def visit(route, group=PRIMARY):
        link = page.locator(f'{group} a[href="#{route}"]')
        link.tap() if touch else link.click()
        page.wait_for_url('**#' + route)
        verify(page, route)

    page.goto(url)
    verify(page, 'play')
    def positions():
        return page.locator(PRIMARY+' a').evaluate_all("""links=>links.map(link=>{
            const r=link.getBoundingClientRect();
            return [r.x,r.y,r.width,r.height].map(v=>Math.round(v))
        })""")
    baseline=positions()
    visit('coach', '.ready')
    visit('arena')
    visit('connect', '.pr-extras')
    visit('arena')
    visit('season', '.pr-extras')
    visit('replay')
    assert positions()==baseline, (w,'replay',positions(),baseline)
    visit('tests')
    assert positions()==baseline, (w,'lab',positions(),baseline)
    visit('lens', SECONDARY)
    visit('train', SECONDARY)
    page.go_back()
    verify(page, 'lens')
    page.go_forward()
    verify(page, 'train')
    page.reload()
    verify(page, 'train')
    # Changing a metric repaints the view without a hash change.
    page.locator('.cv-metrics button[aria-pressed=false]').first.click()
    verify(page, 'train')
    visit('research', SECONDARY)
    visit('tests', SECONDARY)
    visit('arena')
    assert positions()==baseline, (w,'arena',positions(),baseline)
    visit('play')
    assert not errors, errors
    context.close()
    print(f'{w} x {h} main links, laboratory links, history, reload and return passed')


if __name__ == '__main__':
    target = Path(sys.argv[1] if len(sys.argv) > 1 else 'DiceLab.html')
    if not target.exists():
        target = ROOT / target
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel='chrome')
        try:
            for width, height in ((1440, 900), (886, 768), (393, 852), (320, 568)):
                run(chrome, target.resolve(strict=True).as_uri(), width, height)
        finally:
            chrome.close()
