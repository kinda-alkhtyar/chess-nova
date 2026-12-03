"""Core identities, visitor preferences and gameplay model imports."""
from datetime import datetime, timezone
from flask_login import UserMixin
from sqlalchemy import CheckConstraint
from app.extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(32), unique=True, nullable=False, index=True)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(16), nullable=False, default='player')
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    display_name = db.Column(db.String(60), nullable=True)
    bio = db.Column(db.String(500), nullable=True)
    avatar_data = db.Column(db.LargeBinary, nullable=True)
    avatar_mime = db.Column(db.String(16), nullable=True)
    discoverable = db.Column(db.Boolean, nullable=False, default=True)
    public_history = db.Column(db.Boolean, nullable=False, default=False)
    allow_friend_requests = db.Column(db.Boolean, nullable=False, default=True)
    is_enabled = db.Column(db.Boolean, nullable=False, default=True)
    last_seen_at = db.Column(db.DateTime(timezone=True), nullable=True)
    auth_version = db.Column(db.Integer, nullable=False, default=0)
    language = db.Column(db.String(2), nullable=False, default='ar')
    theme = db.Column(db.String(16), nullable=False, default='luxury')
    appearance = db.Column(db.String(5), nullable=False, default='dark')
    reduced_motion = db.Column(db.Boolean, nullable=False, default=False)
    __table_args__ = (CheckConstraint("role IN ('player', 'moderator', 'administrator')", name='valid_role'),)


class VisitorPreference(db.Model):
    __tablename__ = 'visitor_preferences'
    id = db.Column(db.String(36), primary_key=True)
    language = db.Column(db.String(2), nullable=False, default='ar')
    theme = db.Column(db.String(16), nullable=False, default='luxury')
    appearance = db.Column(db.String(5), nullable=False, default='dark')
    reduced_motion = db.Column(db.Boolean, nullable=False, default=False)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    __table_args__ = (
        CheckConstraint("language IN ('ar', 'en')", name='valid_language'),
        CheckConstraint("theme IN ('luxury', 'wood', 'emerald', 'neon')", name='valid_theme'),
        CheckConstraint("appearance IN ('dark', 'light')", name='valid_appearance'),
    )

from app.models.game import LocalGame, LocalMove
from app.models.social import FriendRequest, UserBlock, Notification, PasswordReset, UserReport
