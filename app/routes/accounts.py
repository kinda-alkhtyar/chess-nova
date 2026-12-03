"""Bilingual account pages with CSRF-protected mutations."""
from io import BytesIO
from PIL import Image, UnidentifiedImageError
from flask import Blueprint, request, render_template, redirect, url_for, flash, abort, session, send_file
from flask_login import current_user, login_user, logout_user, login_required
from sqlalchemy import or_, and_
from werkzeug.security import check_password_hash, generate_password_hash
from app.extensions import db, limiter
from app.models import User, utc_now
from app.models.game import LocalGame
from app.models.social import FriendRequest, UserBlock, Notification, UserReport
from app.services import accounts

bp = Blueprint('account', __name__, url_prefix='/account')

def to(endpoint):
    return redirect(url_for(endpoint), code=303)

def error(key, template, **values):
    flash(key)
    return render_template(template, **values), 400

@bp.route('/register', methods=['GET','POST'])
@limiter.limit('5 per minute', methods=['POST'])
def register():
    if current_user.is_authenticated:
        return to('account.dashboard')
    if request.method == 'POST':
        if request.form.get('password') != request.form.get('confirm'):
            return error('password_mismatch', 'account/auth.html', mode='register', title_key='register')
        try:
            user = accounts.register(request.form.get('username'), request.form.get('email'), request.form.get('password'))
        except ValueError as exc:
            return error(str(exc), 'account/auth.html', mode='register', title_key='register')
        owner = session.pop('local_game_owner', None)
        accounts.claim_guest_games(user.id, owner)
        from app.services.preferences import get_preferences
        if session.get('visitor_id'):
            for key,value in get_preferences(session['visitor_id']).items():
                setattr(user,key,value)
            db.session.commit()
        login_user(user)
        session['auth_version'] = user.auth_version
        session.permanent = True
        flash('welcome_player')
        return to('account.dashboard')
    return render_template('account/auth.html', mode='register', title_key='register')

@bp.route('/login', methods=['GET','POST'])
@limiter.limit('5 per minute', methods=['POST'])
def login():
    if current_user.is_authenticated:
        return to('account.dashboard')
    if request.method == 'POST':
        user = accounts.authenticate(request.form.get('identity'), request.form.get('password'))
        if not user:
            return error('login_invalid', 'account/auth.html', mode='login', title_key='login')
        owner = session.pop('local_game_owner', None)
        accounts.claim_guest_games(user.id, owner)
        login_user(user)
        session['auth_version'] = user.auth_version
        user.last_seen_at = utc_now()
        db.session.commit()
        session.permanent = True
        return to('account.dashboard')
    return render_template('account/auth.html', mode='login', title_key='login')

@bp.post('/logout')
@login_required
def logout():
    logout_user()
    session.pop('local_game_owner', None)
    session.pop('auth_version', None)
    flash('logged_out')
    return to('main.index')

@bp.route('/forgot', methods=['GET','POST'])
@limiter.limit('3 per hour', methods=['POST'])
def forgot():
    if request.method == 'POST':
        try:
            accounts.request_reset(request.form.get('email'))
        except Exception:
            from flask import current_app
            current_app.logger.exception('Password reset delivery failed')
        flash('reset_requested')
        return to('account.login')
    return render_template('account/forgot.html', title_key='forgot_password')

@bp.route('/reset/<token>', methods=['GET','POST'])
@limiter.limit('5 per hour', methods=['POST'])
def reset(token):
    if request.method == 'POST':
        if request.form.get('password') != request.form.get('confirm'):
            return error('password_mismatch', 'account/reset.html', title_key='reset_password', token=token)
        try:
            accounts.reset_password(token, request.form.get('password'))
        except ValueError as exc:
            return error(str(exc), 'account/reset.html', title_key='reset_password', token=token)
        flash('password_changed')
        return to('account.login')
    return render_template('account/reset.html', title_key='reset_password', token=token)

@bp.get('/dashboard')
@login_required
def dashboard():
    games = db.session.scalars(db.select(LocalGame).where(LocalGame.owner_user_id == current_user.id).order_by(LocalGame.updated_at.desc()).limit(30)).all()
    total = db.session.scalar(db.select(db.func.count(LocalGame.id)).where(LocalGame.owner_user_id == current_user.id)) or 0
    finished = db.session.scalar(db.select(db.func.count(LocalGame.id)).where(LocalGame.owner_user_id == current_user.id, LocalGame.status == 'finished')) or 0
    computer = db.session.scalars(db.select(LocalGame).where(LocalGame.owner_user_id == current_user.id, LocalGame.mode == 'computer', LocalGame.status == 'finished')).all()
    wins = sum((g.result == '1-0' and g.player_color == 'white') or (g.result == '0-1' and g.player_color == 'black') for g in computer)
    draws = sum(g.result == '1/2-1/2' for g in computer)
    losses = sum(g.result in {'1-0','0-1'} for g in computer) - wins
    return render_template('account/dashboard.html', title_key='dashboard', games=games, total=total, finished=finished, wins=wins, draws=draws, losses=losses)

@bp.route('/profile', methods=['GET','POST'])
@login_required
@limiter.limit('10 per minute', methods=['POST'])
def profile():
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        display = (request.form.get('display_name') or '').strip()
        bio = (request.form.get('bio') or '').strip()
        if not accounts.USERNAME.fullmatch(username) or len(display) > 60 or len(bio) > 500:
            return error('account_invalid', 'account/profile.html', title_key='profile')
        duplicate = db.session.scalar(db.select(User).where(db.func.lower(User.username) == username.lower(), User.id != current_user.id))
        if duplicate:
            return error('account_exists', 'account/profile.html', title_key='profile')
        current_user.username = username
        current_user.display_name = display or None
        current_user.bio = bio or None
        db.session.commit()
        flash('profile_saved')
        return to('account.profile')
    return render_template('account/profile.html', title_key='profile')

@bp.post('/avatar')
@login_required
@limiter.limit('5 per minute')
def avatar():
    file = request.files.get('avatar')
    data = file.read(256 * 1024 + 1) if file else b''
    try:
        if len(data) > 256 * 1024 or not data:
            raise ValueError
        image = Image.open(BytesIO(data))
        if image.format not in {'PNG','JPEG','WEBP'} or image.width * image.height > 4_000_000:
            raise ValueError
        image.load()
        image = image.convert('RGB')
        image.thumbnail((512,512))
        output = BytesIO()
        image.save(output, format='WEBP', quality=84, method=4)
        clean = output.getvalue()
        if len(clean) > 256 * 1024:
            raise ValueError
    except (ValueError, UnidentifiedImageError, OSError):
        flash('avatar_invalid')
        return to('account.profile')
    current_user.avatar_data, current_user.avatar_mime = clean, 'image/webp'
    db.session.commit()
    flash('profile_saved')
    return to('account.profile')

@bp.post('/avatar/remove')
@login_required
def avatar_remove():
    current_user.avatar_data = current_user.avatar_mime = None
    db.session.commit()
    return to('account.profile')

@bp.get('/avatar/<int:user_id>')
def avatar_image(user_id):
    user = db.session.get(User,user_id)
    if not user or not user.avatar_data or (user.id != getattr(current_user,'id',None) and (not user.discoverable or (current_user.is_authenticated and accounts.blocked(current_user.id,user.id)))):
        abort(404)
    response = send_file(BytesIO(user.avatar_data), mimetype=user.avatar_mime, max_age=3600)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response

@bp.route('/security', methods=['GET','POST'])
@login_required
@limiter.limit('5 per minute', methods=['POST'])
def security():
    if request.method == 'POST':
        old, new = request.form.get('old_password'), request.form.get('new_password')
        if not check_password_hash(current_user.password_hash, old or ''):
            return error('login_invalid', 'account/security.html', title_key='security')
        if not accounts.valid_password(new):
            return error('password_invalid', 'account/security.html', title_key='security')
        current_user.password_hash = generate_password_hash(new, method='scrypt')
        current_user.auth_version += 1
        db.session.commit()
        session['auth_version'] = current_user.auth_version
        flash('password_changed')
        return to('account.security')
    return render_template('account/security.html', title_key='security')

@bp.route('/privacy', methods=['GET','POST'])
@login_required
def privacy():
    if request.method == 'POST':
        for name in ('discoverable','public_history','allow_friend_requests'):
            setattr(current_user, name, request.form.get(name) == 'on')
        db.session.commit()
        flash('settings_saved')
        return to('account.privacy')
    return render_template('account/privacy.html', title_key='privacy')

@bp.get('/players')
@login_required
def players():
    query = (request.args.get('q') or '').strip()[:32]
    results = []
    if len(query) >= 2:
        blocked_ids = db.select(UserBlock.blocked_id).where(UserBlock.blocker_id == current_user.id)
        blocked_by = db.select(UserBlock.blocker_id).where(UserBlock.blocked_id == current_user.id)
        results = db.session.scalars(db.select(User).where(User.discoverable.is_(True), User.is_enabled.is_(True), User.id != current_user.id, User.id.not_in(blocked_ids), User.id.not_in(blocked_by), User.username.contains(query, autoescape=True)).limit(20)).all()
    return render_template('account/players.html', title_key='players', players=results, query=query)

@bp.get('/players/<int:user_id>')
@login_required
def player(user_id):
    user = db.session.get(User,user_id)
    if not user or not user.discoverable or accounts.blocked(current_user.id,user_id):
        abort(404)
    games = db.session.scalars(db.select(LocalGame).where(LocalGame.owner_user_id == user_id, LocalGame.status == 'finished').order_by(LocalGame.updated_at.desc()).limit(20)).all() if user.public_history else []
    return render_template('account/player.html', title_key='profile', player=user, games=games)

@bp.get('/friends')
@login_required
def friends():
    rows = db.session.scalars(db.select(FriendRequest).where(or_(FriendRequest.sender_id == current_user.id, FriendRequest.receiver_id == current_user.id)).order_by(FriendRequest.updated_at.desc())).all()
    users = {u.id:u for u in db.session.scalars(db.select(User).where(User.id.in_({x.sender_id for x in rows}|{x.receiver_id for x in rows}))).all()} if rows else {}
    return render_template('account/friends.html', title_key='friends', rows=rows, users=users)

@bp.post('/friends/request/<int:user_id>')
@login_required
@limiter.limit('10 per hour')
def send_friend(user_id):
    receiver = db.session.get(User,user_id)
    if not receiver or not receiver.is_enabled:
        abort(404)
    try:
        accounts.friend_request(current_user, receiver)
    except ValueError as exc:
        flash(str(exc))
    return to('account.friends')

@bp.post('/friends/<int:request_id>/<action>')
@login_required
def friend_action(request_id,action):
    row = db.session.get(FriendRequest,request_id)
    try:
        if action in {'accept','reject'}:
            accounts.respond_friend(row,current_user.id,action)
        elif action == 'remove':
            accounts.remove_friend(row,current_user.id)
        else:
            abort(404)
    except ValueError:
        abort(404)
    return to('account.friends')

@bp.post('/block/<int:user_id>')
@login_required
def block(user_id):
    if not db.session.get(User,user_id):
        abort(404)
    try:
        accounts.block_user(current_user.id,user_id)
    except ValueError:
        abort(400)
    return to('account.friends')

@bp.get('/notifications')
@login_required
def notifications():
    rows = db.session.scalars(db.select(Notification).where(Notification.user_id == current_user.id).order_by(Notification.created_at.desc()).limit(50)).all()
    return render_template('account/notifications.html', title_key='notifications', rows=rows)

@bp.post('/notifications/<int:notification_id>/read')
@login_required
def read_notification(notification_id):
    row = db.session.scalar(db.select(Notification).where(Notification.id == notification_id, Notification.user_id == current_user.id))
    if not row:
        abort(404)
    row.is_read = True
    db.session.commit()
    return to('account.notifications')

@bp.post('/report/<int:user_id>')
@login_required
@limiter.limit('5 per day')
def report_user(user_id):
    if user_id == current_user.id or not db.session.get(User,user_id):
        abort(404)
    reason = (request.form.get('reason') or '').strip()
    if not 10 <= len(reason) <= 500:
        flash('report_invalid')
        return redirect(url_for('account.player',user_id=user_id),code=303)
    db.session.add(UserReport(reporter_id=current_user.id, reported_id=user_id, reason=reason))
    db.session.commit()
    flash('report_received')
    return to('account.players')

@bp.get('/moderation/reports')
@login_required
def moderation_reports():
    if current_user.role not in {'moderator','administrator'}:
        abort(403)
    rows = db.session.scalars(db.select(UserReport).order_by(UserReport.created_at.desc()).limit(100)).all()
    return render_template('account/reports.html', title_key='reports', rows=rows)
