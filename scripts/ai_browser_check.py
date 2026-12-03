"""Phase 03 browser flow and responsive/theme checks."""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE='http://127.0.0.1:5000'
OUT=Path('artifacts/phase03-audit')
OUT.mkdir(parents=True,exist_ok=True)
server=subprocess.Popen([sys.executable,'run.py'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    for _ in range(50):
        try:
            urllib.request.urlopen(BASE+'/',timeout=1).close()
            break
        except Exception:
            time.sleep(.2)
    else:
        raise RuntimeError('server did not start')
    with sync_playwright() as p:
        edge=Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
        browser=p.chromium.launch(executable_path=str(edge),headless=True) if edge.exists() else p.chromium.launch(headless=True)
        page=browser.new_page(viewport={'width':1440,'height':1000})
        errors=[]
        page.on('pageerror',lambda error: errors.append(str(error)))
        page.goto(BASE+'/play/computer',wait_until='networkidle')
        page.locator('#chess-board .square').first.wait_for()
        assert page.locator('#chess-board .square').count()==64
        assert page.locator('#chess-board img').count()==32
        assert page.locator('#engine-choice [value=stockfish]').is_disabled()
        page.locator('[data-square="e2"]').click()
        page.locator('[data-square="e4"]').click()
        page.locator('[data-square="e4"] img').wait_for(timeout=10000)
        expect(page.locator('#move-list li')).to_have_count(2,timeout=15000)
        assert page.locator('#chess-board img').count()==32
        page.reload(wait_until='networkidle')
        expect(page.locator('#move-list li')).to_have_count(2,timeout=10000)
        page.locator('#hint-button').click()
        expect(page.locator('#hint-box')).to_contain_text('e',timeout=10000)
        page.locator('#undo-button').click()
        expect(page.locator('#move-list li')).to_have_count(1,timeout=10000)
        with page.expect_response(lambda r: r.url.endswith('/api/v1/computer-games') and r.request.method=='POST'):
            page.locator('#rematch-button').click()
        expect(page.locator('#move-list li')).to_have_count(1,timeout=10000)
        page.locator('[data-square="e2"]').click()
        page.locator('[data-square="e4"]').click()
        expect(page.locator('#move-list li')).to_have_count(2,timeout=15000)
        page.once('dialog',lambda dialog: dialog.accept())
        page.locator('#resign-button').click()
        expect(page.locator('#analyze-button')).to_be_enabled(timeout=10000)
        page.locator('#analyze-button').click()
        expect(page.locator('#analysis-chart')).to_be_visible(timeout=20000)
        expect(page.locator('#analysis-list li')).to_have_count(2,timeout=20000)
        page.locator('#focus-toggle').click()
        assert page.locator('body').evaluate('(el)=>el.classList.contains("focus-mode")')
        page.locator('#focus-toggle').click()
        page.screenshot(path=str(OUT/'computer-desktop.png'),full_page=True)
        checks=0
        for lang in ['en','ar']:
            if lang=='en':page.get_by_role('button',name='English',exact=True).click()
            else:page.get_by_role('button',name='العربية',exact=True).click()
            for theme in ['luxury','wood','emerald','neon']:
                page.goto(BASE+'/settings')
                page.locator(f'[name=theme][value={theme}]').check()
                page.locator('button[type=submit]').last.click()
                for width in [390,1440]:
                    page.set_viewport_size({'width':width,'height':844})
                    page.goto(BASE+'/play/computer',wait_until='networkidle')
                    page.locator('#chess-board .square').first.wait_for()
                    assert page.locator('html').get_attribute('data-theme')==theme
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'),(lang,theme,width)
                    assert page.locator('#chess-board .square').count()==64
                    page.screenshot(path=str(OUT/f'{lang}-{theme}-{width}.png'),full_page=True)
                    checks+=1
        assert not errors,errors
        print(json.dumps({'status':'passed','responsive_theme_checks':checks,'javascript_errors':errors,'screenshots':17}))
        browser.close()
finally:
    server.terminate()
    server.wait(timeout=5)
