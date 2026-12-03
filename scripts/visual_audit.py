"""Isolated UI matrix: never writes to the user's database or requires a live server."""
import base64
import json
import logging
import os
import sys
import tempfile
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from flask_migrate import upgrade
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from app import create_app
from app.extensions import db


def main():
    output = ROOT / 'artifacts' / 'phase01-audit'
    output.mkdir(parents=True, exist_ok=True)
    results = {'page_checks': 0, 'errors': [], 'screenshots': [], 'accessibility_checks': 0}
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory(prefix='chess-arena-audit-') as temporary:
        app = create_app({'TESTING': True, 'SECRET_KEY': 'isolated-browser-audit',
                          'SQLALCHEMY_DATABASE_URI': 'sqlite:///' + (Path(temporary) / 'audit.db').as_posix(),
                          'RATELIMIT_ENABLED': False, 'SESSION_COOKIE_SECURE': False})
        with app.app_context():
            upgrade(directory=str(ROOT / 'migrations'))
        server = make_server('127.0.0.1', 0, app, threaded=True)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base_url = f'http://127.0.0.1:{server.server_port}'
        try:
            with sync_playwright() as p:
                edge = Path(os.environ.get('PROGRAMFILES(X86)', 'C:/Program Files (x86)')) / 'Microsoft/Edge/Application/msedge.exe'
                browser = p.chromium.launch(executable_path=str(edge), headless=True) if edge.exists() else p.chromium.launch(headless=True)
                for language in ['ar', 'en']:
                    for appearance in ['dark', 'light']:
                        for width in [390, 1440]:
                            shots = []
                            for theme in ['luxury', 'wood', 'emerald', 'neon']:
                                context = browser.new_context(viewport={'width': width, 'height': 1000}, reduced_motion='reduce')
                                page = context.new_page()
                                page.on('pageerror', lambda error: results['errors'].append(str(error)))
                                page.goto(base_url + '/settings')
                                page.locator('#language').select_option(language)
                                page.locator('#appearance').select_option(appearance)
                                page.locator(f'[name=theme][value={theme}]').check()
                                page.locator('.settings-form button').click()
                                page.reload()
                                palette = page.evaluate("""() => {
                                    const s = getComputedStyle(document.documentElement);
                                    const lum = hex => {
                                        let value = hex.trim().replace('#', '');
                                        if (value.length === 3) value = value.split('').map(x => x+x).join('');
                                        const rgb = value.match(/../g).map(x => parseInt(x, 16) / 255).map(x => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4);
                                        return rgb[0] * .2126 + rgb[1] * .7152 + rgb[2] * .0722;
                                    };
                                    const ratio = (a,b) => (Math.max(a,b)+.05)/(Math.min(a,b)+.05);
                                    const checks = [];
                                    for (const fg of ['--text','--muted','--gold','--accent'])
                                        for (const bg of ['--bg','--panel','--panel2'])
                                            checks.push({fg,bg,value:ratio(lum(s.getPropertyValue(fg)),lum(s.getPropertyValue(bg)))});
                                    return checks;
                                }""")
                                for pair in palette:
                                    assert pair['value'] >= (3 if pair['fg'] == '--accent' else 4.5), (theme, appearance, pair)
                                results['accessibility_checks'] += len(palette)
                                page.locator('.primary').hover()
                                assert page.locator('.primary').evaluate('(el) => getComputedStyle(el).transform') == 'none'
                                assert page.locator('html').get_attribute('data-theme') == theme
                                assert page.locator('html').get_attribute('lang') == language
                                for route in ['/', '/arena', '/learn', '/settings', '/roadmap', '/not-found']:
                                    response = page.goto(base_url + route)
                                    page.locator('h1').wait_for()
                                    assert response.status == (404 if route == '/not-found' else 200)
                                    overflow = page.evaluate('document.documentElement.scrollWidth > window.innerWidth')
                                    if overflow:
                                        results['errors'].append(f'Overflow: {language}/{appearance}/{theme}/{width}/{route}')
                                    assert page.locator('h1').count() == 1
                                    for board in page.locator('.board-image').all():
                                        assert board.evaluate('(img) => img.complete && img.naturalWidth > 0')
                                        assert theme in board.get_attribute('src')
                                    results['page_checks'] += 1
                                    if theme == 'luxury' and appearance == 'dark':
                                        slug = route.strip('/') or 'home'
                                        page.screenshot(path=str(output / f'page-{language}-{width}-{slug}.png'), full_page=True)
                                page.goto(base_url + '/settings')
                                name = f'{language}-{appearance}-{width}-{theme}.png'
                                page.screenshot(path=str(output / name), full_page=True)
                                results['screenshots'].append(name)
                                shots.append((theme, base64.b64encode((output / name).read_bytes()).decode()))
                                context.close()
                            sheet = browser.new_page(viewport={'width': 1600, 'height': 1000})
                            sheet.set_content('<html><body style="margin:0;background:#e4e6e5;font:20px Arial"><h2>' + f'{language} / {appearance} / {width}px' + '</h2><div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px">' + ''.join('<div><h3>' + theme + '</h3><img style="width:100%" src="data:image/png;base64,' + data + '"></div>' for theme, data in shots) + '</div></body></html>')
                            sheet.screenshot(path=str(output / f'sheet-{language}-{appearance}-{width}.png'), full_page=True)
                            sheet.close()
                            print(f'Checked {language}/{appearance}/{width}', flush=True)
                # Small phones, tablets, keyboard navigation and JavaScript-free forms.
                for language in ['ar', 'en']:
                    context = browser.new_context(java_script_enabled=False)
                    page = context.new_page()
                    page.goto(base_url + '/settings')
                    page.locator('#language').select_option(language)
                    page.locator('.settings-form button').click()
                    for width in [320, 768]:
                        page.set_viewport_size({'width':width, 'height':900})
                        for route in ['/', '/arena', '/learn', '/settings', '/roadmap', '/not-found']:
                            page.goto(base_url + route)
                            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), (width, language, route)
                            results['page_checks'] += 1
                        page.goto(base_url + '/')
                        page.keyboard.press('Tab')
                        page.keyboard.press('Enter')
                        assert page.locator('main').evaluate('(el) => el === document.activeElement')
                    context.close()
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=5)
            with app.app_context():
                db.session.remove()
                db.engine.dispose()
    (output / 'results.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    print(json.dumps(results))
    assert not results['errors'], results['errors']


if __name__ == '__main__':
    main()
