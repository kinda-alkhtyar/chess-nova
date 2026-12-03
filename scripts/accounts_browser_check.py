"""Phase 04 account flows and bilingual responsive theme audit."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE='http://127.0.0.1:5000'
OUT=Path('artifacts/phase04-audit')
OUT.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    env=os.environ.copy()
    env['DATABASE_URL']='sqlite:///' + (Path(tmp)/'browser.db').as_posix()
    subprocess.run([sys.executable,'-m','flask','--app','run:app','db','upgrade'],env=env,check=True,stdout=subprocess.DEVNULL)
    server=subprocess.Popen([sys.executable,'run.py'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(BASE+'/api/v1/health',timeout=1).close()
                break
            except Exception:
                time.sleep(.2)
        else:
            raise RuntimeError('server did not start')
        with sync_playwright() as p:
            edge=Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
            browser=p.chromium.launch(executable_path=str(edge),headless=True) if edge.exists() else p.chromium.launch(headless=True)
            page=browser.new_page(viewport={'width':1440,'height':900})
            errors=[]
            page.on('pageerror',lambda error: errors.append(str(error)))
            page.goto(BASE+'/account/register')
            page.locator('[name=username]').fill('BrowserPlayer')
            page.locator('[name=email]').fill('browser@example.com')
            page.locator('[name=password]').fill('Browserpass1234')
            page.locator('[name=confirm]').fill('Browserpass1234')
            page.locator('button.primary').click()
            expect(page).to_have_url(BASE+'/account/dashboard')
            expect(page.locator('h1')).to_contain_text('BrowserPlayer')
            page.goto(BASE+'/account/profile')
            page.locator('[name=display_name]').fill('Nova Knight')
            page.locator('form.account-form button.primary').last.click()
            expect(page.locator('h1')).to_contain_text('Nova Knight')
            page.goto(BASE+'/account/privacy')
            expect(page.locator('[name=discoverable]')).to_be_checked()
            checks=0
            for lang in ['ar','en']:
                page.goto(BASE+'/account/dashboard')
                if page.locator('html').get_attribute('lang') != lang:
                    page.get_by_role('button',name='العربية' if lang=='ar' else 'English',exact=True).click()
                for theme in ['luxury','wood','emerald','neon']:
                    page.goto(BASE+'/settings')
                    page.locator(f'[name=theme][value={theme}]').check()
                    page.locator('button[type=submit]').last.click()
                    for width in [390,1440]:
                        page.set_viewport_size({'width':width,'height':844})
                        for route in ['dashboard','profile','friends','players','notifications','privacy','security']:
                            page.goto(BASE+'/account/'+route,wait_until='networkidle')
                            assert page.locator('html').get_attribute('lang')==lang
                            assert page.locator('html').get_attribute('data-theme')==theme
                            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'),(lang,theme,width,route)
                            expect(page.locator('h1')).to_be_visible()
                            checks+=1
                        page.screenshot(path=str(OUT/f'{lang}-{theme}-{width}.png'),full_page=True)
            assert not errors,errors
            print(json.dumps({'status':'passed','account_page_checks':checks,'javascript_errors':errors,'screenshots':16}))
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=5)
        time.sleep(1)
