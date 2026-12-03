"""Environment configuration is evaluated for each application instance."""
import os
from pathlib import Path


def configuration(instance_path):
    environment = os.getenv('APP_ENV', 'development')
    if environment not in {'development', 'testing', 'production'}:
        raise ValueError('APP_ENV must be development, testing or production')
    database_url = os.getenv('DATABASE_URL')
    if database_url and database_url.startswith('postgres://'):
        database_url = 'postgresql+psycopg://' + database_url[len('postgres://'):]
    elif database_url and database_url.startswith('postgresql://'):
        database_url = 'postgresql+psycopg://' + database_url[len('postgresql://'):]
    return dict(
        APP_ENV=environment,
        SECRET_KEY=os.getenv('SECRET_KEY'),
        SQLALCHEMY_DATABASE_URI=database_url or 'sqlite:///' + (Path(instance_path) / 'chess_arena.db').as_posix(),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={'pool_pre_ping': True, 'pool_recycle': 300} if database_url and database_url.startswith('postgresql') else {},
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=environment == 'production',
        MAX_CONTENT_LENGTH=320 * 1024,
        PUBLIC_BASE_URL=os.getenv('PUBLIC_BASE_URL') or os.getenv('RENDER_EXTERNAL_URL'),
        RENDER_EXTERNAL_URL=os.getenv('RENDER_EXTERNAL_URL'),
        SMTP_HOST=os.getenv('SMTP_HOST'),
        SMTP_PORT=int(os.getenv('SMTP_PORT','587')),
        SMTP_USER=os.getenv('SMTP_USER'),
        SMTP_PASSWORD=os.getenv('SMTP_PASSWORD'),
        SMTP_FROM=os.getenv('SMTP_FROM'),
        SMTP_STARTTLS=os.getenv('SMTP_STARTTLS','true').lower() == 'true',
        WTF_CSRF_TIME_LIMIT=3600,
        RATELIMIT_STORAGE_URI=os.getenv('RATELIMIT_STORAGE_URI', 'memory://'),
        RATELIMIT_HEADERS_ENABLED=True,
        TESTING=environment == 'testing',
    )
