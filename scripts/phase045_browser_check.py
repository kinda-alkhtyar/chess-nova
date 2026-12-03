"""All accessible Phase 04 pages across language, theme and viewport combinations."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE='http://127.0.0.1:5000'
OUT=Path('artifacts/phase045-audit')
OUT.mkdir(parents=True,exist_ok=True)
GUEST=['/','/arena','/learn','/roadmap','/settings','/play/local','/play/computer',
       '/account/login','/account/register','/account/forgot','/account/reset/audit-token']
PLAYER=['/account/dashboard','/account/profile','/account/friends','/account/players',
        '/account/players/1','/account/notifications','/account/privacy','/account/security']
with tempfile.TemporaryDirectory() as tmp:
    env=os.environ.copy()
    env['DATABASE_URL']='sqlite:///' + (Path(tmp)/'browser.db').as_posix()
    subprocess.run([sys.executable,'-m','flask','--app','run:app','db','upgrade'],env=env,check=True,stdout=subprocess.DEVNULL)
    log=open(OUT/'server.log','w',encoding='utf-8')
    server=subprocess.Popen([sys.executable,'run.py'],env=env,stdout=log,stderr=subprocess.STDOUT)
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
            guests=browser.new_context(viewport={'width':1440,'height':900})
            players=browser.new_context(viewport={'width':1440,'height':900})
            guest=guests.new_page()
            player=players.new_page()
            errors=[]
            for page in [guest,player]:
                page.on('pageerror',lambda error: errors.append(str(error)))
                page.on('console',lambda message: errors.append(message.text) if message.type=='error' else None)
            player.goto(BASE+'/account/register')
            for name,value in [('username','AuditPlayer'),('email','audit@example.test'),('password','AuditPass1234'),('confirm','AuditPass1234')]:
                player.locator('[name='+name+']').fill(value)
            player.locator('button.primary').click()
            assert player.url.endswith('/account/dashboard')
            checks=0
            times=[]
            for lang in ['ar','en']:
                for theme in ['luxury','wood','emerald','neon']:
                    for page in [guest,player]:
                        page.goto(BASE+'/settings')
                        page.locator('select[name=language]').select_option(lang)
                        page.locator('[name=theme][value='+theme+']').check()
                        page.locator('button[type=submit]').last.click()
                    for width in [390,1440]:
                        for page,routes in [(guest,GUEST),(player,PLAYER)]:
                            page.set_viewport_size({'width':width,'height':844})
                            for route in routes:
                                start=time.perf_counter()
                                response=page.goto(BASE+route,wait_until='networkidle')
                                times.append(round((time.perf_counter()-start)*1000))
                                assert response.status==200,(lang,theme,width,route,response.status)
                                assert page.locator('html').get_attribute('lang')==lang
                                assert page.locator('html').get_attribute('data-theme')==theme
                                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),(lang,theme,width,route)
                                assert page.locator('h1').first.is_visible(),(lang,theme,width,route)
                                checks+=1
                        if lang in ['ar','en'] and theme in ['luxury','neon']:
                            player.screenshot(path=str(OUT/f'{lang}-{theme}-{width}.png'),full_page=True)
            assert not errors,errors
            times.sort()
            print(json.dumps({'status':'passed','page_checks':checks,'javascript_errors':errors,
                              'median_ms':times[len(times)//2],'p95_ms':times[int(len(times)*.95)],'screenshots':8}))
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=5)
        log.close()
        time.sleep(1)
