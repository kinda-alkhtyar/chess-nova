"""Phase 02 local game browser smoke and responsive visual audit."""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = 'http://127.0.0.1:5000'
OUT = Path('artifacts/phase02-audit')
OUT.mkdir(parents=True, exist_ok=True)
server = subprocess.Popen([sys.executable, 'run.py'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(50):
    try:
        urllib.request.urlopen(BASE + '/', timeout=1).close()
        break
    except Exception:
        time.sleep(.2)
else:
    raise RuntimeError('Local server did not start')
with sync_playwright() as p:
    edge = Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
    browser = p.chromium.launch(executable_path=str(edge), headless=True) if edge.exists() else p.chromium.launch(headless=True)
    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(BASE + '/play/local', wait_until='networkidle')
    page.locator('#chess-board .square').first.wait_for()
    assert page.locator('#chess-board .square').count() == 64
    assert page.locator('#chess-board img').count() == 32
    page.locator('[data-square="e2"]').click()
    page.locator('[data-square="e4"]').click()
    page.locator('[data-square="e4"] img').wait_for(timeout=5000)
    assert page.locator('[data-square="e4"] img').count() == 1
    page.reload(wait_until='networkidle')
    assert page.locator('[data-square="e4"] img').count() == 1
    page.locator('[data-square="e7"]').drag_to(page.locator('[data-square="e5"]'))
    page.locator('[data-square="e5"] img').wait_for(timeout=5000)
    assert page.locator('[data-square="e5"] img').count() == 1
    page.locator('#replay-start').click()
    assert page.locator('[data-square="e2"] img').count() == 1
    page.locator('#replay-end').click()
    assert page.locator('[data-square="e4"] img').count() == 1
    page.locator('#focus-toggle').click()
    assert page.locator('body').evaluate('(el) => el.classList.contains("focus-mode")')
    page.locator('#focus-toggle').click()
    page.locator('#sound-toggle').click()
    assert page.locator('#sound-toggle').get_attribute('aria-pressed') == 'true'
    page.screenshot(path=str(OUT / 'local-en-desktop.png'), full_page=True)
    for lang in ['en', 'ar']:
        if lang == 'en':
            page.get_by_role('button', name='English', exact=True).click()
        else:
            page.get_by_role('button', name='العربية', exact=True).click()
        for theme in ['luxury', 'wood', 'emerald', 'neon']:
            page.goto(BASE + '/settings')
            page.locator(f'[name=theme][value={theme}]').check()
            page.locator('button[type=submit]').last.click()
            for width in [390, 1440]:
                page.set_viewport_size({'width':width,'height':844})
                page.goto(BASE + '/play/local', wait_until='networkidle')
                page.locator('#chess-board .square').first.wait_for()
                assert page.locator('html').get_attribute('data-theme') == theme
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), (lang,theme,width)
                assert page.locator('#chess-board .square').count() == 64
                page.screenshot(path=str(OUT / f'{lang}-{theme}-{width}.png'), full_page=True)
    assert not errors, errors
    print(json.dumps({'status':'passed','gameplay_checks':10,'responsive_theme_checks':16,'javascript_errors':errors,'screenshots':17}))
    browser.close()
server.terminate()
server.wait(timeout=5)
