"""Environment configuration is evaluated for each application instance."""
import os
from pathlib import Path


def configuration(instance_path):
    environment = os.getenv('APP_ENV', 'development')
    if environment not in {'development', 'testing', 'production'}:
        raise ValueError('APP_ENV must be development, testing or production')
    return dict(
        APP_ENV=environment,
        SECRET_KEY=os.getenv('SECRET_KEY'),
        SQLALCHEMY_DATABASE_URI=os.getenv('DATABASE_URL') or 'sqlite:///' + (Path(instance_path) / 'chess_arena.db').as_posix(),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=environment == 'production',
        MAX_CONTENT_LENGTH=64 * 1024,
        WTF_CSRF_TIME_LIMIT=3600,
        RATELIMIT_STORAGE_URI=os.getenv('RATELIMIT_STORAGE_URI', 'memory://'),
        RATELIMIT_HEADERS_ENABLED=True,
        TESTING=environment == 'testing',
    )
