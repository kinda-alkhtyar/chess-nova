from flask import Blueprint, render_template, request, session, redirect, url_for, flash, abort
from app.extensions import limiter, db
from flask_login import current_user
from app.services.preferences import update_preferences
from app.utils.i18n import translate

bp = Blueprint('main', __name__)

@bp.get('/')
def index():
    return render_template('home.html', title_key='home')

@bp.get('/arena')
def arena():
    return render_template('arena.html', title_key='arena')

@bp.get('/learn')
def learn():
    return render_template('learn.html', title_key='learn')

@bp.get('/roadmap')
def roadmap():
    return render_template('roadmap.html', title_key='roadmap')

@bp.route('/settings', methods=['GET', 'POST'])
@limiter.limit('30 per minute', methods=['POST'])
def settings():
    if request.method == 'POST':
        try:
            session['visitor_id'] = update_preferences(session.get('visitor_id'), {
                'language': request.form.get('language'),
                'theme': request.form.get('theme'),
                'appearance': request.form.get('appearance'),
                'reduced_motion': request.form.get('reduced_motion') == 'on',
            })
        except ValueError:
            abort(400)
        session.permanent = True
        if current_user.is_authenticated:
            from app.services.preferences import get_preferences
            preference = get_preferences(session['visitor_id'])
            for key,value in preference.items():
                setattr(current_user,key,value)
            db.session.commit()
        flash('settings_saved')
        return redirect(url_for('main.settings'), code=303)
    return render_template('settings.html', title_key='settings')

@bp.post('/language')
def language():
    try:
        session['visitor_id'] = update_preferences(session.get('visitor_id'), {'language': request.form.get('language')})
    except ValueError:
        abort(400)
    session.permanent = True
    if current_user.is_authenticated:
        current_user.language = request.form.get('language')
        db.session.commit()
    destination = request.form.get('destination', 'main.index')
    if destination not in {'main.index', 'main.arena', 'main.learn', 'main.roadmap', 'main.settings', 'main.local_play', 'main.computer_play', 'account.login', 'account.register', 'account.forgot', 'account.dashboard', 'account.profile', 'account.friends', 'account.players', 'account.notifications', 'account.privacy', 'account.security'}:
        destination = 'main.index'
    return redirect(url_for(destination), code=303)

@bp.get('/play/local')
def local_play():
    return render_template('games/local.html', title_key='local_game')

@bp.get('/play/computer')
def computer_play():
    return render_template('games/computer.html', title_key='computer_game')
