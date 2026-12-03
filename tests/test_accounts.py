import re
from urllib.parse import urlparse
from app.extensions import db
from app.models import User
from app.models.game import LocalGame
from app.models.social import FriendRequest, Notification, PasswordReset
from app.services import accounts


def csrf(client, path='/account/login'):
    page = client.get(path).text
    return re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)

def post(client,path,data):
    return client.post(path,data={'csrf_token':csrf(client,path if '<' not in path else '/account/login'),**data})

def register(client,name,email):
    return post(client,'/account/register',{'username':name,'email':email,'password':'Strongpass1234','confirm':'Strongpass1234'})

def login(client,name,password='Strongpass1234'):
    return post(client,'/account/login',{'identity':name,'password':password})

def logout(client):
    return client.post('/account/logout',data={'csrf_token':csrf(client,'/account/dashboard')})

def test_registration_login_hash_and_csrf(app,client):
    assert client.post('/account/register',data={}).status_code == 400
    assert register(client,'Alice','ALICE@example.com').status_code == 303
    with app.app_context():
        u=db.session.scalar(db.select(User).where(User.username=='Alice'))
        assert u.email=='alice@example.com' and u.password_hash.startswith('scrypt:')
        assert 'Strongpass1234' not in u.password_hash
        assert u.role=='player'
    assert client.get('/account/dashboard').status_code==200
    assert logout(client).status_code==303
    assert client.get('/account/dashboard').status_code==302
    assert login(client,'alice','wrongpassword').status_code==400
    assert login(client,'ALICE@EXAMPLE.COM').status_code==303
    assert register(app.test_client(),'alice','other@example.com').status_code==400

def test_guest_claim_and_isolation(app,client):
    page=client.get('/play/local')
    token=re.search(r'<meta name="csrf-token" content="([^"]+)"',page.text).group(1)
    created=client.post('/api/v1/local-games',json={},headers={'X-CSRFToken':token}).json
    game_id=created['id']
    other=app.test_client()
    assert other.get('/api/v1/local-games/'+game_id).status_code==404
    register(client,'PlayerOne','p1@example.com')
    with app.app_context():
        assert db.session.get(LocalGame,game_id).owner_user_id is not None
    assert client.get('/api/v1/local-games/'+game_id).status_code==200
    assert game_id in client.get('/account/dashboard').text
    logout(client)
    assert client.get('/api/v1/local-games/'+game_id).status_code==404
    login(client,'PlayerOne')
    assert client.get('/api/v1/local-games/'+game_id).status_code==200
    register(other,'PlayerTwo','p2@example.com')
    assert other.get('/api/v1/local-games/'+game_id).status_code==404

def test_profile_privacy_avatar_and_password(app,client):
    register(client,'Cedar','cedar@example.com')
    assert post(client,'/account/profile',{'username':'Cedar2','display_name':'Cedar King','bio':'Chess'}).status_code==303
    assert post(client,'/account/privacy',{'discoverable':'on'}).status_code==303
    with app.app_context():
        u=db.session.scalar(db.select(User).where(User.username=='Cedar2'))
        assert u.display_name=='Cedar King' and not u.public_history
    assert post(client,'/account/security',{'old_password':'Strongpass1234','new_password':'Newstrong1234'}).status_code==303
    logout(client)
    assert login(client,'Cedar2','Strongpass1234').status_code==400
    assert login(client,'Cedar2','Newstrong1234').status_code==303

def test_reset_token_one_time(app,client,monkeypatch):
    register(client,'ResetMe','reset@example.com')
    links=[]
    monkeypatch.setattr(accounts,'send_reset_email',lambda _address,link:links.append(link))
    assert post(client,'/account/forgot',{'email':'reset@example.com'}).status_code==303
    assert len(links)==1
    path=urlparse(links[0]).path
    with app.app_context():
        assert db.session.scalar(db.select(PasswordReset)).token_hash not in links[0]
    assert post(client,path,{'password':'Anotherpass123','confirm':'Anotherpass123'}).status_code==303
    assert post(client,path,{'password':'Thirdpass1234','confirm':'Thirdpass1234'}).status_code==400
    assert client.get('/account/dashboard').status_code==302
    assert login(client,'ResetMe','Anotherpass123').status_code==303

def test_friend_request_notification_and_block(app,client):
    register(client,'FriendA','fa@example.com')
    second=app.test_client()
    register(second,'FriendB','fb@example.com')
    with app.app_context():
        a=db.session.scalar(db.select(User).where(User.username=='FriendA')).id
        b=db.session.scalar(db.select(User).where(User.username=='FriendB')).id
    assert second.get('/account/players?q=FriendA').status_code==200
    assert client.post(f'/account/friends/request/{b}',data={'csrf_token':csrf(client,'/account/friends')}).status_code==303
    with app.app_context():
        row=db.session.scalar(db.select(FriendRequest))
        rid=row.id
        assert row.status=='pending'
        assert db.session.scalar(db.select(Notification).where(Notification.user_id==b))
    assert client.post(f'/account/friends/{rid}/accept',data={'csrf_token':csrf(client,'/account/friends')}).status_code==404
    assert second.post(f'/account/friends/{rid}/accept',data={'csrf_token':csrf(second,'/account/friends')}).status_code==303
    assert client.post(f'/account/block/{b}',data={'csrf_token':csrf(client,'/account/friends')}).status_code==303
    assert client.get(f'/account/players/{b}').status_code==404
    assert second.get(f'/account/players/{a}').status_code==404


def test_avatar_api_preferences_and_moderation(app,client):
    from io import BytesIO
    from PIL import Image
    assert client.get('/api/v1/account/me').status_code==401
    register(client,'AvatarA','avatar@example.com')
    image=Image.new('RGB',(50,50),'#55aa88')
    blob=BytesIO()
    image.save(blob,format='PNG')
    blob.seek(0)
    result=client.post('/account/avatar',data={'csrf_token':csrf(client,'/account/profile'),'avatar':(blob,'avatar.png')},content_type='multipart/form-data')
    assert result.status_code==303
    assert client.get('/account/avatar/1').headers['Content-Type'].startswith('image/webp')
    bad=client.post('/account/avatar',data={'csrf_token':csrf(client,'/account/profile'),'avatar':(BytesIO(b'<script>'), 'fake.png')},content_type='multipart/form-data')
    assert bad.status_code==303
    assert client.get('/api/v1/account/me').json['username']=='AvatarA'
    assert client.get('/api/v1/account/games').json['games']==[]
    assert client.get('/api/v1/account/friends').json['friends']==[]
    assert client.get('/api/v1/account/notifications').json['notifications']==[]
    assert client.get('/account/moderation/reports').status_code==403
    form={'language':'en','theme':'neon','appearance':'light','reduced_motion':'on'}
    assert post(client,'/settings',form).status_code==303
    assert client.get('/api/v1/account/me').json['theme']=='neon'
    logout(client)
    login(client,'AvatarA')
    assert 'data-theme="neon"' in client.get('/account/dashboard').text

def test_report_and_private_player_search(app,client):
    register(client,'Reporter','rep@example.com')
    second=app.test_client()
    register(second,'Target','target@example.com')
    with app.app_context():
        target=db.session.scalar(db.select(User).where(User.username=='Target')).id
    assert client.post(f'/account/report/{target}',data={'csrf_token':csrf(client,'/account/dashboard'),'reason':'Repeated harassment in messages'}).status_code==303
    with app.app_context():
        from app.models.social import UserReport
        assert db.session.scalar(db.select(UserReport)).reported_id==target
    assert post(second,'/account/privacy',{}).status_code==303
    assert client.get('/api/v1/account/players?q=Target').json['players']==[]
    assert client.get(f'/account/players/{target}').status_code==404


def test_phase04_migration_preserves_existing_games(tmp_path):
    from flask_migrate import upgrade
    from sqlalchemy import text
    from app import create_app
    application=create_app({'TESTING':True,'SECRET_KEY':'migration-test','SQLALCHEMY_DATABASE_URI':'sqlite:///' + (tmp_path/'legacy.db').as_posix(),'RATELIMIT_ENABLED':False})
    with application.app_context():
        upgrade(revision='8c83bbd7e981')
        with db.engine.begin() as conn:
            conn.execute(text("INSERT INTO users (id,username,email,password_hash,role,created_at) VALUES (1,'legacy','legacy@example.com','oldhash','player','2026-01-01')"))
            conn.execute(text("INSERT INTO local_games (id,owner_token,mode,start_fen,fen,move_uci,status,increment_seconds,version,created_at,updated_at) VALUES ('oldgame','oldtoken','local','8/8/8/8/8/8/8/K6k w - - 0 1','8/8/8/8/8/8/8/K6k w - - 0 1','','finished',0,0,'2026-01-01','2026-01-01')"))
        upgrade()
        assert db.session.get(User,1).username=='legacy'
        assert db.session.get(LocalGame,'oldgame').owner_token=='oldtoken'
        assert db.session.get(LocalGame,'oldgame').owner_user_id is None
        assert db.session.get(User,1).auth_version==0
        db.session.remove()
        db.engine.dispose()


def test_production_requires_postgresql(monkeypatch):
    import pytest
    from app import create_app
    monkeypatch.setenv('APP_ENV','production')
    monkeypatch.delenv('DATABASE_URL',raising=False)
    with pytest.raises(ValueError,match='PostgreSQL'):
        create_app({'SECRET_KEY':'x'*40})
    monkeypatch.setenv('DATABASE_URL','postgres://user:pass@localhost/nova')
    app=create_app({'SECRET_KEY':'x'*40})
    assert app.config['SQLALCHEMY_DATABASE_URI'].startswith('postgresql+psycopg://')
