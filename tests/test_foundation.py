import re
import pytest
from sqlalchemy.exc import IntegrityError
from flask_migrate import downgrade, upgrade
from sqlalchemy import inspect
from app import create_app
from app.extensions import db
from app.models import VisitorPreference, User
from app.services.preferences import update_preferences
from app.utils.i18n import CATALOGS


def token(client, path='/settings'):
    page = client.get(path).get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)


@pytest.mark.parametrize('path', ['/', '/arena', '/learn', '/settings', '/roadmap'])
@pytest.mark.parametrize('language', ['ar', 'en'])
def test_pages_and_languages(client, path, language):
    result = client.post('/language', data={'csrf_token': token(client), 'language': language, 'destination': 'main.index'})
    assert result.status_code == 303
    response = client.get(path)
    assert response.status_code == 200
    assert f'lang="{language}"' in response.text
    assert ('dir="rtl"' if language == 'ar' else 'dir="ltr"') in response.text
    assert CATALOGS[language]['settings'] in response.text


def test_defaults_and_catalog_parity(client):
    assert set(CATALOGS['ar']) == set(CATALOGS['en'])
    assert all(CATALOGS[lang].values() for lang in CATALOGS)
    assert 'lang="ar" dir="rtl"' in client.get('/').text


def test_settings_persist_and_isolate(app, client):
    response = client.post('/settings', data={'csrf_token': token(client), 'language': 'en', 'theme': 'emerald', 'appearance': 'light', 'reduced_motion': 'on'}, follow_redirects=True)
    assert response.status_code == 200
    assert 'Your preferences have been saved.' in response.text
    assert 'data-theme="emerald"' in response.text
    assert 'data-appearance="light"' in response.text
    with client.session_transaction() as session:
        visitor_id = session['visitor_id']
    with app.app_context():
        row = db.session.get(VisitorPreference, visitor_id)
        assert row.language == 'en' and row.reduced_motion is True
    assert 'lang="ar"' in app.test_client().get('/').text
    assert 'lang="en"' in client.get('/').text


@pytest.mark.parametrize('route,data', [('/language', {'language':'en'}), ('/settings', {'language':'en', 'theme':'luxury','appearance':'dark'})])
def test_csrf_required(client, route, data):
    result = client.post(route, data=data)
    assert result.status_code == 400
    assert CATALOGS['ar']['error_400'] in result.text


@pytest.mark.parametrize('field,value', [('language','de'),('theme','<script>'),('appearance','other')])
def test_invalid_settings_rejected(app, client, field, value):
    data = dict(language='ar', theme='luxury', appearance='dark', csrf_token=token(client))
    data[field] = value
    assert client.post('/settings', data=data).status_code == 400
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(VisitorPreference)) == 0


def test_language_redirect_allowlist(client):
    result = client.post('/language', data={'csrf_token':token(client), 'language':'en', 'destination':'https://evil.example'})
    assert result.status_code == 303 and result.location == '/'


def test_headers_and_error_pages(client):
    response = client.get('/missing')
    assert response.status_code == 404
    assert CATALOGS['ar']['error_404'] in response.text
    assert "default-src 'self'" in response.headers['Content-Security-Policy']
    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    assert client.get('/language').status_code == 405
    assert client.get('/api/v1/missing').json['error']['code'] == 404


def test_health_database_failure(app, client):
    assert client.get('/api/v1/health').json['database'] == 'ok'
    with app.app_context():
        db.drop_all()
    response = client.get('/api/v1/health')
    assert response.status_code == 503
    assert response.json['database'] == 'unavailable'


def test_database_constraints_and_rollback(app):
    with app.app_context():
        db.session.add(VisitorPreference(id='invalid', language='xx', theme='luxury', appearance='dark'))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()
        db.session.add(User(username='learner', email='learner@example.test', password_hash='test-hash'))
        db.session.commit()
        db.session.add(User(username='learner', email='other@example.test', password_hash='test-hash'))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()
        assert db.session.scalar(db.select(db.func.count()).select_from(User)) == 1


def test_migration_round_trip(app):
    with app.app_context():
        downgrade(revision='base')
        assert 'users' not in inspect(db.engine).get_table_names()
        upgrade()
        assert {'users', 'visitor_preferences'} <= set(inspect(db.engine).get_table_names())


def test_factory_isolation(app):
    other = create_app({'TESTING':True, 'SECRET_KEY':'other', 'SQLALCHEMY_DATABASE_URI':'sqlite://', 'RATELIMIT_ENABLED':False})
    assert other is not app
    assert other.config['SQLALCHEMY_DATABASE_URI'] != app.config['SQLALCHEMY_DATABASE_URI']


def test_production_secret_required(monkeypatch):
    monkeypatch.setenv('APP_ENV','production')
    monkeypatch.delenv('SECRET_KEY', raising=False)
    with pytest.raises(ValueError, match='SECRET_KEY'):
        create_app()


def test_production_headers_and_cookies(client, app):
    app.config.update(APP_ENV='production', SESSION_COOKIE_SECURE=True)
    response = client.get('/settings')
    assert 'max-age=' in response.headers['Strict-Transport-Security']
    cookie = response.headers['Set-Cookie']
    assert 'Secure' in cookie and 'HttpOnly' in cookie and 'SameSite=Lax' in cookie


def test_service_rejects_unknown_fields(app):
    with app.app_context():
        with pytest.raises(ValueError):
            update_preferences(None, {'role':'administrator'})
        with pytest.raises(ValueError):
            update_preferences(None, {'reduced_motion':'false'})


def test_local_links_and_assets(client):
    for route in ['/', '/arena', '/learn', '/settings', '/roadmap']:
        html = client.get(route).text
        for link in re.findall(r'(?:href|src)="([^"#]+)"', html):
            assert link.startswith('/'), link
            assert client.get(link).status_code == 200, link


def test_403_and_500_templates(app, client):
    from flask import abort
    @app.get('/test-forbidden')
    def forbidden():
        abort(403)
    @app.get('/test-failure')
    def failure():
        raise RuntimeError('internal-only-secret')
    app.config.update(TESTING=False, PROPAGATE_EXCEPTIONS=False)
    assert client.get('/test-forbidden').status_code == 403
    response = client.get('/test-failure')
    assert response.status_code == 500
    assert 'internal-only-secret' not in response.text


def test_rate_limit(tmp_path):
    application = create_app({'TESTING':True, 'SECRET_KEY':'test', 'WTF_CSRF_ENABLED':False, 'SQLALCHEMY_DATABASE_URI':'sqlite:///' + (tmp_path / 'limited.db').as_posix(), 'RATELIMIT_ENABLED':True})
    with application.app_context():
        upgrade()
    client = application.test_client()
    for _ in range(30):
        assert client.post('/settings', data={'language':'ar','theme':'luxury','appearance':'dark'}).status_code == 303
    assert client.post('/settings', data={'language':'ar','theme':'luxury','appearance':'dark'}).status_code == 429

    with application.app_context():
        db.session.remove()
        db.engine.dispose()
