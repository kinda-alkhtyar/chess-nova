"""Session-bound computer play, background thinking, hints and analysis."""
from flask import Blueprint, jsonify, request
from flask_login import current_user
from sqlalchemy import or_
from app.extensions import db, limiter
from app.models.game import LocalGame
from app.api.games import token
from app.services.local_games import GameError
from app.services import computer_games as games
from app.ai.stockfish_uci import available
from app.ai import jobs

bp = Blueprint('computer', __name__, url_prefix='/api/v1/computer-games')


@bp.errorhandler(GameError)
def game_error(error):
    return jsonify(error={'code': error.code}), error.status


@bp.get('/engines')
def engines():
    return jsonify(educational=True, stockfish=available())


@bp.get('')
def list_games():
    if not token() and not current_user.is_authenticated:
        return jsonify(games=[])
    owner = or_(LocalGame.owner_user_id == current_user.id, (LocalGame.owner_user_id.is_(None) & (LocalGame.owner_token == token()))) if current_user.is_authenticated else (LocalGame.owner_user_id.is_(None) & (LocalGame.owner_token == token()))
    found = db.session.scalars(db.select(LocalGame).where(owner, LocalGame.mode == 'computer').order_by(LocalGame.updated_at.desc()).limit(30)).all()
    return jsonify(games=[{'id': g.id, 'status': g.status, 'result': g.result, 'engine': g.ai_engine,
                           'level': g.ai_level, 'color': g.player_color, 'updated_at': g.updated_at.isoformat()} for g in found])


@bp.post('')
@limiter.limit('20 per minute')
def create():
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) != {'engine', 'level', 'color'}:
        raise GameError('invalid_request')
    return jsonify(games.create(token(True), body['engine'], body['level'], body['color'])), 201


@bp.get('/<game_id>')
def get(game_id):
    return jsonify(games.state(games.checked(game_id, token())))


@bp.post('/<game_id>/moves')
def move(game_id):
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) != {'uci', 'version'}:
        raise GameError('invalid_request')
    return jsonify(games.human_move(game_id, token(), body['uci'], body['version']))


@bp.post('/<game_id>/think')
def think(game_id):
    return jsonify(games.poll(game_id, token()))


@bp.post('/<game_id>/undo')
def undo(game_id):
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) != {'version'}:
        raise GameError('invalid_request')
    return jsonify(games.undo(game_id, token(), body['version']))


@bp.post('/<game_id>/resign')
def resign(game_id):
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) != {'version'}:
        raise GameError('invalid_request')
    return jsonify(games.resign(game_id, token(), body['version']))


@bp.post('/<game_id>/hint')
@limiter.limit('20 per minute')
def hint(game_id):
    return jsonify(games.request_hint(game_id, token())), 202


@bp.get('/<game_id>/hint')
def hint_result(game_id):
    return jsonify(games.hint_result(game_id, token()))


@bp.post('/<game_id>/analysis')
@limiter.limit('5 per minute')
def analyse(game_id):
    return jsonify(games.request_analysis(game_id, token()))


@bp.get('/<game_id>/analysis')
def analysis_result(game_id):
    return jsonify(games.analysis_result(game_id, token()))


@bp.post('/<game_id>/cancel')
def cancel(game_id):
    games.checked(game_id, token())
    jobs.cancel(game_id)
    return jsonify(status='cancelled')
