"""Durable guest games, with one authoritative state per local game."""
from datetime import datetime, timezone
from app.extensions import db


def now():
    return datetime.now(timezone.utc)


class LocalGame(db.Model):
    __tablename__ = 'local_games'
    id = db.Column(db.String(36), primary_key=True)
    owner_token = db.Column(db.String(36), nullable=False, index=True)
    owner_user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True, index=True)
    mode = db.Column(db.String(12), nullable=False, default='local')
    ai_engine = db.Column(db.String(16), nullable=True)
    ai_level = db.Column(db.String(16), nullable=True)
    player_color = db.Column(db.String(5), nullable=True)
    analysis_json = db.Column(db.Text, nullable=True)
    start_fen = db.Column(db.String(100), nullable=False)
    fen = db.Column(db.String(100), nullable=False)
    move_uci = db.Column(db.Text, nullable=False, default='')
    status = db.Column(db.String(12), nullable=False, default='active')
    result = db.Column(db.String(7), nullable=True)
    reason = db.Column(db.String(40), nullable=True)
    initial_seconds = db.Column(db.Integer, nullable=True)
    increment_seconds = db.Column(db.Integer, nullable=False, default=0)
    white_ms = db.Column(db.Integer, nullable=True)
    black_ms = db.Column(db.Integer, nullable=True)
    clock_started_at = db.Column(db.DateTime(timezone=True), nullable=True)
    version = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now, onupdate=now)


class LocalMove(db.Model):
    __tablename__ = 'local_moves'
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.String(36), db.ForeignKey('local_games.id', ondelete='CASCADE'), nullable=False, index=True)
    ply = db.Column(db.Integer, nullable=False)
    uci = db.Column(db.String(5), nullable=False)
    san = db.Column(db.String(16), nullable=False)
    fen = db.Column(db.String(100), nullable=False)
    white_ms = db.Column(db.Integer, nullable=True)
    black_ms = db.Column(db.Integer, nullable=True)
    __table_args__ = (db.UniqueConstraint('game_id', 'ply', name='uq_local_moves_game_ply'),)
