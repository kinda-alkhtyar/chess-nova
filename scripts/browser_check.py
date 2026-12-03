"""Run against a local server: python scripts/browser_check.py."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

output = Path('artifacts')
output.mkdir(exist_ok=True)
with sync_playwright() as p:
    edge = Path(os.environ.get('PROGRAMFILES(X86)', 'C:/Program Files (x86)')) / 'Microsoft/Edge/Application/msedge.exe'
    browser = p.chromium.launch(executable_path=str(edge), headless=True) if edge.exists() else p.chromium.launch(headless=True)
    context = browser.new_context(viewport={'width': 1440, 'height': 1000})
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto('http://127.0.0.1:5000/', wait_until='networkidle')
    assert page.locator('html').get_attribute('lang') == 'ar'
    page.screenshot(path=str(output / 'home-ar-desktop.png'), full_page=True)
    page.get_by_role('button', name='English', exact=True).click()
    assert page.locator('html').get_attribute('dir') == 'ltr'
    page.get_by_role('link', name='Settings', exact=True).click()
    page.get_by_label('Modern emerald', exact=True).check()
    page.get_by_label('Appearance', exact=True).select_option('light')
    page.get_by_label('Reduce motion', exact=True).check()
    page.get_by_role('button', name='Save preferences').click()
    assert page.get_by_role('status').inner_text() == 'Your preferences have been saved.'
    page.reload()
    assert page.locator('html').get_attribute('data-theme') == 'emerald'
    assert page.locator('html').get_attribute('data-appearance') == 'light'
    page.screenshot(path=str(output / 'settings-en-desktop.png'), full_page=True)
    for language in ['en', 'ar']:
        if language == 'ar':
            page.get_by_role('button', name='العربية', exact=True).click()
        for width in [390, 768, 1440]:
            page.set_viewport_size({'width':width, 'height':844})
            for route in ['/', '/arena', '/learn', '/settings', '/roadmap', '/not-found']:
                response = page.goto('http://127.0.0.1:5000' + route, wait_until='networkidle')
                assert response.status == (404 if route == '/not-found' else 200)
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), (route, width, language)
                assert page.locator('h1').count() == 1
    page.goto('http://127.0.0.1:5000/settings')
    page.locator('[name=theme][value=luxury]').check()
    page.locator('#appearance').select_option('dark')
    page.get_by_role('button', name='حفظ التفضيلات').click()
    page.set_viewport_size({'width':390,'height':844})
    page.goto('http://127.0.0.1:5000/')
    page.screenshot(path=str(output / 'home-ar-mobile.png'), full_page=True)
    assert not errors, errors
    print(json.dumps({'status':'passed', 'responsive_page_checks':36, 'javascript_errors':errors, 'screenshots':3}))
    browser.close()
