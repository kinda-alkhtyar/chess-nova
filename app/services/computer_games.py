"""Computer game rules and durable transitions on top of Phase 02 state."""
import json
import random
import chess
from sqlalchemy import update
from app.extensions import db
from app.models.game import LocalGame, LocalMove
from app.chess_engine.board_manager import from_game
from app.services.local_games import GameError, new_game, owner_game, make_move, serialize, finish, utc_now
from app.ai import jobs, stockfish_uci
from app.ai.educational import LEVELS, evaluate


def checked(game_id, owner):
    game = owner_game(game_id, owner)
    if game.mode != 'computer':
        raise GameError('not_found', 404)
    return game


def create(owner, engine, level, color):
    if engine not in {'educational', 'stockfish'} or level not in LEVELS or color not in {'white', 'black', 'random'}:
        raise GameError('invalid_setup')
    if engine == 'stockfish' and not stockfish_uci.available():
        raise GameError('stockfish_unavailable', 503)
    actual = random.choice(('white', 'black')) if color == 'random' else color
    game = new_game(owner, mode='computer', ai_engine=engine, ai_level=level, player_color=actual)
    if actual == 'black':
        schedule(game)
    return state(game)


def ai_turn(game, board=None):
    board = board or from_game(game)
    return game.status == 'active' and (board.turn == chess.WHITE) != (game.player_color == 'white')


def schedule(game):
    if not ai_turn(game):
        return None
    try:
        return jobs.submit(game.id, game.version, 'move', game.fen, game.ai_engine, game.ai_level)
    except RuntimeError as exc:
        raise GameError(str(exc), 503) from exc


def state(game):
    data = serialize(game)
    if ai_turn(game):
        data['legal'] = {}
    data['thinking'] = bool(ai_turn(game))
    data['evaluation_cp'] = evaluate(from_game(game))
    data['analysis'] = json.loads(game.analysis_json) if game.analysis_json else None
    return data


def human_move(game_id, owner, uci, version):
    game = checked(game_id, owner)
    if ai_turn(game):
        raise GameError('not_player_turn', 409)
    if game.status != 'active':
        raise GameError('game_finished', 409)
    result = make_move(game_id, owner, uci, version)
    db.session.refresh(game)
    jobs.cancel(game.id)
    if ai_turn(game):
        schedule(game)
    return state(game)


def poll(game_id, owner):
    game = checked(game_id, owner)
    if not ai_turn(game):
        return state(game)
    job = jobs.get(game.id, 'move')
    if not job or job['version'] != game.version:
        schedule(game)
        return state(game)
    if not job['future'].done():
        return state(game)
    jobs.clear(game.id, 'move')
    try:
        answer = job['future'].result()
    except stockfish_uci.StockfishUnavailable as exc:
        raise GameError(str(exc), 503) from exc
    if answer and answer['uci'] in [move.uci() for move in from_game(game).legal_moves] and job['version'] == game.version:
        make_move(game.id, owner, answer['uci'], game.version)
        db.session.refresh(game)
    return state(game)


def undo(game_id, owner, version):
    game = checked(game_id, owner)
    if type(version) is not int or version != game.version:
        raise GameError('stale_state', 409)
    board = from_game(game)
    human = game.player_color == 'white'
    if not any((ply % 2 == 1) == human for ply in range(1, len(board.move_stack) + 1)):
        raise GameError('nothing_to_undo')
    jobs.cancel(game.id)
    while board.move_stack:
        board.pop()
        if board.turn == human:
            break
    kept = len(board.move_stack)
    db.session.execute(db.delete(LocalMove).where(LocalMove.game_id == game.id, LocalMove.ply > kept))
    changed = db.session.execute(update(LocalGame).where(LocalGame.id == game.id, LocalGame.version == version).values(
        move_uci=' '.join(move.uci() for move in board.move_stack), fen=board.fen(), status='active',
        result=None, reason=None, analysis_json=None, version=version + 1, updated_at=utc_now())).rowcount
    if changed != 1:
        db.session.rollback()
        raise GameError('stale_state', 409)
    db.session.commit()
    db.session.refresh(game)
    return state(game)


def resign(game_id, owner, version):
    game = checked(game_id, owner)
    jobs.cancel(game.id)
    return state_after_finish(game, finish(game.id, owner, 'resign', color=game.player_color, expected_version=version))


def state_after_finish(game, _result):
    db.session.refresh(game)
    return state(game)


def request_hint(game_id, owner):
    game = checked(game_id, owner)
    if game.status != 'active' or ai_turn(game):
        raise GameError('hint_unavailable', 409)
    try:
        job_id = jobs.submit(game.id, game.version, 'hint', game.fen, game.ai_engine, game.ai_level)
    except RuntimeError as exc:
        raise GameError(str(exc), 503) from exc
    return {'job_id': job_id, 'status': 'thinking'}


def hint_result(game_id, owner):
    game = checked(game_id, owner)
    job = jobs.get(game.id, 'hint')
    if not job or job['version'] != game.version:
        return {'status': 'stale'}
    if not job['future'].done():
        return {'status': 'thinking'}
    jobs.clear(game.id, 'hint')
    try:
        answer = job['future'].result()
    except stockfish_uci.StockfishUnavailable as exc:
        raise GameError(str(exc), 503) from exc
    return {'status': 'ready', 'move': answer}


def request_analysis(game_id, owner):
    game = checked(game_id, owner)
    if game.status != 'finished':
        raise GameError('analysis_requires_finished', 409)
    if game.analysis_json:
        return {'status': 'ready', 'analysis': json.loads(game.analysis_json)}
    try:
        job_id = jobs.submit(game.id, game.version, 'analysis', game.start_fen, game.move_uci.split(), game.ai_engine)
    except RuntimeError as exc:
        raise GameError(str(exc), 503) from exc
    return {'job_id': job_id, 'status': 'thinking'}


def analysis_result(game_id, owner):
    game = checked(game_id, owner)
    if game.analysis_json:
        return {'status': 'ready', 'analysis': json.loads(game.analysis_json)}
    job = jobs.get(game.id, 'analysis')
    if not job or job['version'] != game.version:
        return {'status': 'stale'}
    if not job['future'].done():
        return {'status': 'thinking'}
    jobs.clear(game.id, 'analysis')
    try:
        result = job['future'].result()
    except stockfish_uci.StockfishUnavailable as exc:
        raise GameError(str(exc), 503) from exc
    game.analysis_json = json.dumps(result)
    db.session.commit()
    return {'status': 'ready', 'analysis': result}
