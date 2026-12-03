"""Validation, password recovery, account ownership and social transactions."""
import hashlib
import secrets
import smtplib
import re
from datetime import timedelta, timezone
from email.message import EmailMessage
from flask import current_app, url_for, request
from sqlalchemy import or_, and_
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db
from app.models import User, utc_now
from app.models.game import LocalGame
from app.models.social import PasswordReset, FriendRequest, UserBlock, Notification

USERNAME = re.compile(r'^[A-Za-z0-9_]{3,32}$')
EMAIL = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')

def valid_password(value):
    return isinstance(value, str) and 12 <= len(value) <= 128 and any(c.isalpha() for c in value) and any(c.isdigit() for c in value)

def register(username, email, password):
    username = (username or '').strip()
    email = (email or '').strip().lower()
    if not USERNAME.fullmatch(username) or not EMAIL.fullmatch(email) or len(email) > 254 or not valid_password(password):
        raise ValueError('account_invalid')
    if db.session.scalar(db.select(User).where(db.func.lower(User.username) == username.lower(), User.id != -1)) or db.session.scalar(db.select(User).where(db.func.lower(User.email) == email)):
        raise ValueError('account_exists')
    user = User(username=username, email=email, password_hash=generate_password_hash(password, method='scrypt'), role='player')
    db.session.add(user)
    db.session.commit()
    return user

def authenticate(identity, password):
    identity = (identity or '').strip().lower()
    user = db.session.scalar(db.select(User).where(or_(db.func.lower(User.username) == identity, db.func.lower(User.email) == identity))) if identity else None
    if user and user.is_enabled and check_password_hash(user.password_hash, password or ''):
        return user
    return None

def claim_guest_games(user_id, owner_token):
    if owner_token:
        db.session.execute(db.update(LocalGame).where(LocalGame.owner_token == owner_token, LocalGame.owner_user_id.is_(None)).values(owner_user_id=user_id))
        db.session.commit()

def request_reset(email):
    user = db.session.scalar(db.select(User).where(db.func.lower(User.email) == (email or '').strip().lower()))
    if not user or not user.is_enabled:
        return
    token = secrets.token_urlsafe(32)
    row = PasswordReset(user_id=user.id, token_hash=hashlib.sha256(token.encode()).hexdigest(), expires_at=utc_now() + timedelta(minutes=30))
    db.session.add(row)
    db.session.commit()
    base = current_app.config.get('PUBLIC_BASE_URL')
    if current_app.config['APP_ENV'] == 'production' and not base:
        current_app.logger.error('PUBLIC_BASE_URL or RENDER_EXTERNAL_URL is required for password reset')
        return
    send_reset_email(user.email, (base.rstrip('/') if base else request.url_root.rstrip('/')) + url_for('account.reset', token=token))

def send_reset_email(address, link):
    host = current_app.config.get('SMTP_HOST')
    sender = current_app.config.get('SMTP_FROM')
    if not host or not sender:
        current_app.logger.warning('Password reset requested but SMTP is not configured')
        return
    message = EmailMessage()
    message['Subject'] = 'Chess Nova — password reset'
    message['From'] = sender
    message['To'] = address
    message.set_content('Your Chess Nova password reset link expires in 30 minutes:\n' + link)
    with smtplib.SMTP(host, current_app.config.get('SMTP_PORT', 587), timeout=10) as smtp:
        if current_app.config.get('SMTP_STARTTLS', True):
            smtp.starttls()
        if current_app.config.get('SMTP_USER'):
            smtp.login(current_app.config['SMTP_USER'], current_app.config.get('SMTP_PASSWORD', ''))
        smtp.send_message(message)

def reset_password(token, password):
    if not valid_password(password):
        raise ValueError('password_invalid')
    row = db.session.scalar(db.select(PasswordReset).where(PasswordReset.token_hash == hashlib.sha256((token or '').encode()).hexdigest()))
    if not row or row.expires_at.replace(tzinfo=timezone.utc) <= utc_now():
        raise ValueError('reset_invalid')
    user = db.session.get(User, row.user_id)
    if not user or not user.is_enabled:
        raise ValueError('reset_invalid')
    user.password_hash = generate_password_hash(password, method='scrypt')
    user.auth_version += 1
    db.session.execute(db.delete(PasswordReset).where(PasswordReset.user_id == user.id))
    db.session.commit()
    return user

def blocked(a, b):
    return db.session.scalar(db.select(UserBlock).where(or_(and_(UserBlock.blocker_id == a, UserBlock.blocked_id == b), and_(UserBlock.blocker_id == b, UserBlock.blocked_id == a)))) is not None

def friend_request(sender, receiver):
    if sender.id == receiver.id or blocked(sender.id, receiver.id) or not receiver.allow_friend_requests:
        raise ValueError('friend_unavailable')
    existing = db.session.scalar(db.select(FriendRequest).where(or_(and_(FriendRequest.sender_id == sender.id, FriendRequest.receiver_id == receiver.id), and_(FriendRequest.sender_id == receiver.id, FriendRequest.receiver_id == sender.id))))
    if existing:
        if existing.status == 'accepted' or existing.status == 'pending':
            raise ValueError('friend_exists')
        if existing.sender_id == receiver.id:
            existing.status = 'accepted'
            db.session.add(Notification(user_id=receiver.id, actor_id=sender.id, kind='friend', message_key='friend_accepted'))
        else:
            existing.status = 'pending'
            db.session.add(Notification(user_id=receiver.id, actor_id=sender.id, kind='friend', message_key='friend_request_received'))
    else:
        db.session.add(FriendRequest(sender_id=sender.id, receiver_id=receiver.id))
        db.session.add(Notification(user_id=receiver.id, actor_id=sender.id, kind='friend', message_key='friend_request_received'))
    db.session.commit()

def respond_friend(row, user_id, action):
    if not row or row.receiver_id != user_id or row.status != 'pending' or action not in {'accept','reject'}:
        raise ValueError('friend_unavailable')
    row.status = 'accepted' if action == 'accept' else 'rejected'
    if action == 'accept':
        db.session.add(Notification(user_id=row.sender_id, actor_id=user_id, kind='friend', message_key='friend_accepted'))
    db.session.commit()

def remove_friend(row, user_id):
    if not row or user_id not in {row.sender_id,row.receiver_id}:
        raise ValueError('friend_unavailable')
    db.session.delete(row)
    db.session.commit()

def block_user(blocker, target):
    if blocker == target:
        raise ValueError('friend_unavailable')
    if not db.session.get(UserBlock, (blocker,target)):
        db.session.add(UserBlock(blocker_id=blocker, blocked_id=target))
    db.session.execute(db.delete(FriendRequest).where(or_(and_(FriendRequest.sender_id == blocker, FriendRequest.receiver_id == target), and_(FriendRequest.sender_id == target, FriendRequest.receiver_id == blocker))))
    db.session.commit()
