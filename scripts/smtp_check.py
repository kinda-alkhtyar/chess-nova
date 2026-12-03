"""Send and redeem a password reset email through disposable local Mailpit."""
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from flask_migrate import upgrade
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app

MAILPIT = Path('C:/laragon/bin/mailpit/1.22.3/mailpit.exe')
if not MAILPIT.exists():
    raise SystemExit('Mailpit binary unavailable')

with tempfile.TemporaryDirectory() as tmp:
    server=subprocess.Popen([str(MAILPIT),'--database',str(Path(tmp)/'mailpit.db'),
        '--smtp','127.0.0.1:1026','--listen','127.0.0.1:8026','--quiet'],
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen('http://127.0.0.1:8026/api/v1/messages',timeout=1).close()
                break
            except Exception:
                time.sleep(.1)
        else:
            raise RuntimeError('Mailpit did not start')
        app=create_app({'TESTING':True,'SECRET_KEY':'smtp-test-only-secret',
            'SQLALCHEMY_DATABASE_URI':'sqlite:///' + (Path(tmp)/'accounts.db').as_posix(),
            'SMTP_HOST':'127.0.0.1','SMTP_PORT':1026,'SMTP_FROM':'Chess Nova <no-reply@example.test>',
            'SMTP_STARTTLS':False,'RATELIMIT_ENABLED':False})
        with app.app_context():
            upgrade()
        client=app.test_client()
        def csrf(path):
            return re.search(r'name="csrf_token" value="([^"]+)"',client.get(path).text).group(1)
        registration=client.post('/account/register',data={'csrf_token':csrf('/account/register'),
            'username':'MailpitPlayer','email':'mailpit@example.test',
            'password':'MailpitPass123','confirm':'MailpitPass123'})
        assert registration.status_code==303
        forgot=client.post('/account/forgot',data={'csrf_token':csrf('/account/forgot'),'email':'mailpit@example.test'})
        assert forgot.status_code==303
        messages=json.load(urllib.request.urlopen('http://127.0.0.1:8026/api/v1/messages'))['messages']
        assert len(messages)==1
        message=json.load(urllib.request.urlopen('http://127.0.0.1:8026/api/v1/message/'+messages[0]['ID']))
        link=re.search(r'http://[^\s]+/account/reset/[^\s]+',message['Text']).group(0)
        from urllib.parse import urlsplit
        path=urlsplit(link).path
        reset=client.post(path,data={'csrf_token':csrf(path),'password':'NewMailPass123','confirm':'NewMailPass123'})
        assert reset.status_code==303
        login=client.post('/account/login',data={'csrf_token':csrf('/account/login'),'identity':'MailpitPlayer','password':'NewMailPass123'})
        assert login.status_code==303
        print(json.dumps({'status':'passed','delivered_messages':len(messages),'reset_redeemed':True}))
        from app.extensions import db
        with app.app_context():
            db.session.remove()
            db.engine.dispose()
    finally:
        server.terminate()
        server.wait(timeout=5)
        time.sleep(1)
