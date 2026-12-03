"""Opt-in real PostgreSQL checks. Use disposable databases only."""
import os
import re
from uuid import uuid4
import pytest
from flask_migrate import upgrade
from sqlalchemy import text
from app import create_app
from app.extensions import db
from app.models import User
from app.models.game import LocalGame
from app.services import accounts

URL = os.getenv('CHESS_NOVA_TEST_POSTGRES_URL')
OLD_URL = os.getenv('CHESS_NOVA_TEST_POSTGRES_UPGRADE_URL')
pytestmark = pytest.mark.skipif(not URL or not OLD_URL, reason='disposable PostgreSQL URLs not configured')

def app_for(url):
    return create_app({'TESTING': True, 'SECRET_KEY': 'postgres-test-only-secret',
                       'SQLALCHEMY_DATABASE_URI': url, 'RATELIMIT_ENABLED': False})

def csrf(client, path):
    return re.search(r'name="csrf_token" value="([^"]+)"', client.get(path).text).group(1)

def test_postgres_account_game_reset_survives_app_restart(monkeypatch):
    app = app_for(URL)
    with app.app_context():
        upgrade()
    client = app.test_client()
    username = 'pg_' + uuid4().hex[:12]
    email = username + '@example.test'
    registered = client.post('/account/register', data={'csrf_token': csrf(client,'/account/register'),
        'username': username, 'email': email, 'password': 'PostgresPass123', 'confirm': 'PostgresPass123'})
    assert registered.status_code == 303
    page = client.get('/play/local')
    token = re.search(r'<meta name="csrf-token" content="([^"]+)"', page.text).group(1)
    game = client.post('/api/v1/local-games', json={}, headers={'X-CSRFToken':token}).json
    assert game['id']
    links=[]
    monkeypatch.setattr(accounts,'send_reset_email',lambda _address,link:links.append(link))
    assert client.post('/account/forgot',data={'csrf_token':csrf(client,'/account/forgot'),'email':email}).status_code==303
    assert len(links)==1
    with app.app_context():
        uid=db.session.scalar(db.select(User.id).where(User.username==username))
        assert db.session.get(LocalGame,game['id']).owner_user_id==uid
        db.session.remove()
        db.engine.dispose()
    restarted=app_for(URL)
    with restarted.app_context():
        assert db.session.scalar(db.select(User.id).where(User.username==username))==uid
        assert db.session.get(LocalGame,game['id']).owner_user_id==uid
        db.session.remove()
        db.engine.dispose()
    new_client=restarted.test_client()
    assert new_client.post('/account/login', data={'csrf_token':csrf(new_client,'/account/login'),
        'identity':username,'password':'PostgresPass123'}).status_code==303
    assert new_client.get('/api/v1/local-games/'+game['id']).status_code==200
    assert game['id'] in new_client.get('/account/dashboard').text
    from urllib.parse import urlsplit
    path=urlsplit(links[0]).path
    assert new_client.post(path,data={'csrf_token':csrf(new_client,path),'password':'PostgresNew123','confirm':'PostgresNew123'}).status_code==303
    assert new_client.get('/account/dashboard').status_code==302
    assert new_client.post('/account/login', data={'csrf_token':csrf(new_client,'/account/login'),
        'identity':username,'password':'PostgresNew123'}).status_code==303

def test_postgres_upgrade_preserves_phase03_data():
    app=app_for(OLD_URL)
    with app.app_context():
        upgrade(revision='8c83bbd7e981')
        with db.engine.begin() as conn:
            conn.execute(text("INSERT INTO users (username,email,password_hash,role,created_at) VALUES ('old_pg','old_pg@example.test','oldhash','player',NOW())"))
            conn.execute(text("INSERT INTO local_games (id,owner_token,mode,start_fen,fen,move_uci,status,increment_seconds,version,created_at,updated_at) VALUES ('old-pg-game','old-token','local','8/8/8/8/8/8/8/K6k w - - 0 1','8/8/8/8/8/8/8/K6k w - - 0 1','','finished',0,0,NOW(),NOW())"))
        upgrade()
        assert db.session.scalar(db.select(User.username).where(User.email=='old_pg@example.test'))=='old_pg'
        assert db.session.get(LocalGame,'old-pg-game').owner_token=='old-token'
        assert db.session.get(LocalGame,'old-pg-game').owner_user_id is None
        db.session.remove()
        db.engine.dispose()


def test_production_config_stockfish_and_host_guard(monkeypatch):
    import chess
    from app.ai import stockfish_uci
    binary=os.getenv('CHESS_NOVA_TEST_STOCKFISH_PATH')
    if not binary:
        pytest.skip('Stockfish test binary not configured')
    monkeypatch.setenv('STOCKFISH_PATH',binary)
    app=create_app({'APP_ENV':'production','TESTING':True,'SECRET_KEY':'production-test-key-with-forty-chars-123',
        'SQLALCHEMY_DATABASE_URI':URL,'PUBLIC_BASE_URL':'https://chess-nova.onrender.com',
        'RATELIMIT_ENABLED':False})
    with app.app_context():
        client=app.test_client()
        good=client.get('/api/v1/computer-games/engines',base_url='https://chess-nova.onrender.com')
        assert good.status_code==200 and good.json['stockfish']
        bad=client.get('/api/v1/computer-games/engines',base_url='https://evil.example')
        assert bad.status_code==400
        email=db.session.scalar(db.select(User.email).limit(1))
        links=[]
        monkeypatch.setattr(accounts,'send_reset_email',lambda _address,link:links.append(link))
        forgot_page=client.get('/account/forgot',base_url='https://chess-nova.onrender.com')
        csrf_token=re.search(r'name="csrf_token" value="([^"]+)"',forgot_page.text).group(1)
        forgot=client.post('/account/forgot',data={'csrf_token':csrf_token,'email':email},base_url='https://chess-nova.onrender.com',headers={'Referer':'https://chess-nova.onrender.com/account/forgot'})
        assert forgot.status_code==303 and len(links)==1
        assert links[0].startswith('https://chess-nova.onrender.com/account/reset/')
        for level in ('beginner','easy','intermediate','advanced','expert'):
            move=stockfish_uci.choose(chess.STARTING_FEN,level=level)['uci']
            assert chess.Move.from_uci(move) in chess.Board().legal_moves
