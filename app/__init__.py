import secrets
from pathlib import Path
from datetime import timedelta
from flask import Flask, g, session, render_template, request, jsonify, redirect, url_for, flash
from flask_login import current_user
from dotenv import load_dotenv
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix
from app.config import configuration
from app.extensions import db, migrate, csrf, login_manager, limiter, socketio


def create_app(test_config=None):
    load_dotenv()
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(configuration(app.instance_path))
    if test_config:
        app.config.update(test_config)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    if not app.config['SECRET_KEY']:
        if app.config['APP_ENV'] == 'production':
            raise ValueError('SECRET_KEY is required in production')
        key_file = Path(app.instance_path) / '.secret_key'
        try:
            with key_file.open('x') as stream:
                stream.write(secrets.token_hex(32))
        except FileExistsError:
            pass
        app.config['SECRET_KEY'] = key_file.read_text().strip()
    if app.config['APP_ENV'] == 'production' and len(app.config['SECRET_KEY']) < 32:
        raise ValueError('Production SECRET_KEY must contain at least 32 characters')
    if app.config['APP_ENV'] == 'production' and not app.config['SQLALCHEMY_DATABASE_URI'].startswith('postgresql+psycopg://'):
        raise ValueError('A persistent PostgreSQL DATABASE_URL is required in production')
    if app.config['APP_ENV'] == 'production' and app.config.get('PUBLIC_BASE_URL'):
        from urllib.parse import urlsplit
        public_url = urlsplit(app.config['PUBLIC_BASE_URL'])
        if public_url.scheme != 'https' or not public_url.hostname or public_url.username or public_url.password or public_url.path not in {'', '/'}:
            raise ValueError('PUBLIC_BASE_URL must be an HTTPS origin')
        hosts = {public_url.hostname}
        render_url = app.config.get('RENDER_EXTERNAL_URL')
        if render_url:
            hosts.add(urlsplit(render_url).hostname)
        app.config['TRUSTED_HOSTS'] = list(hosts)
    app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=14 if app.config['APP_ENV'] == 'production' else 180)
    if app.config['APP_ENV'] == 'production':
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = 'account.login'
    login_manager.login_message = 'login_required'
    limiter.init_app(app)
    socketio.init_app(app)
    from app.models import User
    from app.routes.main import bp as main_bp
    from app.routes.accounts import bp as account_bp
    from app.api.health import bp as api_bp
    from app.api.games import bp as games_bp
    from app.api.computer import bp as computer_bp
    from app.api.accounts import bp as account_api_bp
    from app.services.preferences import get_preferences, DEFAULTS
    from app.utils.i18n import translate
    from app.security.headers import add_security_headers
    app.register_blueprint(main_bp)
    app.register_blueprint(account_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(games_bp)
    app.register_blueprint(computer_bp)
    app.register_blueprint(account_api_bp)
    app.after_request(add_security_headers)

    @app.after_request
    def private_cache(response):
        if request.path.startswith('/account/') or request.path.startswith('/api/v1/account/'):
            response.headers['Cache-Control'] = 'private, no-store'
        return response

    @login_manager.unauthorized_handler
    def unauthorized():
        if request.path.startswith('/api/'):
            return jsonify(error={'code': 401, 'message': 'Authentication required'}), 401
        flash('login_required')
        return redirect(url_for('account.login'), code=302)

    @login_manager.user_loader
    def load_user(user_id):
        try:
            user = db.session.get(User, int(user_id))
            return user if user and user.is_enabled and session.get('auth_version') == user.auth_version else None
        except (ValueError, TypeError):
            return None

    @app.before_request
    def preferences():
        g.preferences = DEFAULTS.copy()
        # Health probes must remain independent of browser preference storage.
        if current_user.is_authenticated:
            g.preferences = {key: getattr(current_user, key) for key in DEFAULTS}
        elif request.endpoint not in {'static', 'api.health'} and session.get('visitor_id'):
            g.preferences = get_preferences(session['visitor_id'])

    csrf.init_app(app)

    @app.context_processor
    def template_context():
        return dict(t=translate, prefs=getattr(g, 'preferences', DEFAULTS), current_phase=4)

    @app.errorhandler(HTTPException)
    def http_error(error):
        code = error.code or 500
        if request.path.startswith('/api/'):
            return jsonify(error={'code': code, 'message': translate('error_' + str(code)) if code in {400,403,404,405,413,429,500,503} else translate('error_500')}), code
        return render_template('errors/error.html', code=code, title_key='error_title', error_key='error_' + str(code) if code in {400,403,404,405,413,429,500,503} else 'error_500'), code

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return http_error(error)

    @app.cli.command('check-db')
    def check_db():
        import click
        db.session.execute(db.select(User).limit(1))
        click.echo('Database ready')

    return app
