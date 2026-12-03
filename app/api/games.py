"""Guest local-game API. Cookies bind a game to one browser session."""
from uuid import uuid4
from flask import Blueprint, request, session, jsonify, Response
from app.extensions import db, limiter
from app.models.game import LocalGame
from app.services.local_games import new_game, import_game, owner_game, serialize, make_move, finish, GameError
from app.chess_engine.board_manager import pgn_text

bp = Blueprint('games', __name__, url_prefix='/api/v1/local-games')


def token(create=False):
    value = session.get('local_game_owner')
    if not value and create:
        value = session['local_game_owner'] = str(uuid4())
        session.permanent = True
    return value


@bp.errorhandler(GameError)
def game_error(error):
    return jsonify(error={'code': error.code}), error.status


@bp.get('')
def list_games():
    if not token():
        return jsonify(games=[])
    games = db.session.scalars(db.select(LocalGame).where(LocalGame.owner_token == token(), LocalGame.mode == 'local').order_by(LocalGame.updated_at.desc()).limit(30)).all()
    return jsonify(games=[{'id': g.id, 'status': g.status, 'result': g.result, 'updated_at': g.updated_at.isoformat()} for g in games])


@bp.post('')
@limiter.limit('20 per minute')
def create_game():
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) - {'initial_seconds','increment_seconds','start_fen'}:
        raise GameError('invalid_request')
    game = new_game(token(True), body.get('initial_seconds'), body.get('increment_seconds', 0), body.get('start_fen') or None) if body.get('start_fen') else new_game(token(True), body.get('initial_seconds'), body.get('increment_seconds', 0))
    return jsonify(serialize(game)), 201


@bp.post('/import')
@limiter.limit('10 per minute')
def import_pgn():
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or not isinstance(body.get('pgn'), str):
        raise GameError('invalid_request')
    game = import_game(token(True), body['pgn'])
    return jsonify(serialize(game)), 201


@bp.get('/<game_id>')
def game_state(game_id):
    game = owner_game(game_id, token())
    if game.mode != 'local':
        raise GameError('not_found', 404)
    return jsonify(serialize(game))


@bp.post('/<game_id>/moves')
def move(game_id):
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) != {'uci', 'version'}:
        raise GameError('invalid_request')
    game = owner_game(game_id, token())
    if game.mode != 'local':
        raise GameError('not_found', 404)
    return jsonify(make_move(game_id, token(), body['uci'], body['version']))


@bp.post('/<game_id>/finish')
def finish_game(game_id):
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) - {'action','color','version'}:
        raise GameError('invalid_request')
    game = owner_game(game_id, token())
    if game.mode != 'local':
        raise GameError('not_found', 404)
    return jsonify(finish(game_id, token(), body.get('action'), body.get('color'), body.get('version')))


@bp.get('/<game_id>/pgn')
def export_pgn(game_id):
    game = owner_game(game_id, token())
    return Response(pgn_text(game) + '\n', mimetype='application/x-chess-pgn', headers={'Content-Disposition': 'attachment; filename="chess-nova-game.pgn"', 'Cache-Control': 'no-store'})
