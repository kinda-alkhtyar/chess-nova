"""Regressions discovered during the Phase 01 acceptance review."""
import re
from flask_migrate import upgrade
from app import create_app
from app.extensions import db


def csrf(client):
    return re.search(r'name="csrf_token" value="([^"]+)"', client.get('/settings').text).group(1)


def test_health_ignores_saved_preferences_when_database_unavailable(app, client):
    client.post('/language', data={'language': 'en', 'csrf_token': csrf(client)})
    with app.app_context():
        db.drop_all()
    response = client.get('/api/v1/health')
    assert response.status_code == 503
    assert response.json['database'] == 'unavailable'


def test_rate_limit_preserves_english_locale(tmp_path):
    app = create_app({'TESTING': True, 'SECRET_KEY': 'regression-test',
                      'WTF_CSRF_ENABLED': False, 'RATELIMIT_ENABLED': True,
                      'SQLALCHEMY_DATABASE_URI': 'sqlite:///' + (tmp_path / 'rate.db').as_posix()})
    with app.app_context():
        upgrade()
    client = app.test_client()
    for _ in range(30):
        assert client.post('/settings', data={'language':'en', 'theme':'luxury', 'appearance':'dark'}).status_code == 303
    response = client.post('/settings', data={'language':'en', 'theme':'luxury', 'appearance':'dark'})
    assert response.status_code == 429
    assert 'Too many requests.' in response.text
    assert 'lang="en"' in response.text
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


def test_expired_csrf_uses_saved_language(client):
    client.post('/language', data={'language': 'en', 'csrf_token': csrf(client)})
    response = client.post('/settings', data={'csrf_token': 'invalid'})
    assert response.status_code == 400
    assert 'Invalid request or expired form.' in response.text
