"""Local game transactions, clocks and draw rules."""
from datetime import datetime, timezone
from uuid import uuid4
import chess
from sqlalchemy import update
from flask_login import current_user
from flask import has_request_context
from app.extensions import db
from app.models.game import LocalGame, LocalMove
from app.chess_engine.board_manager import from_game, pgn_text, parse_pgn
from app.chess_engine.game_rules import outcome, claimable_draws, legal_moves


def utc_now():
    return datetime.now(timezone.utc)


class GameError(ValueError):
    def __init__(self, code, status=400):
        super().__init__(code)
        self.code, self.status = code, status


def owner_game(game_id, owner_token):
    game = db.session.get(LocalGame, game_id)
    if game is None or not ((owner_token and game.owner_token == owner_token and game.owner_user_id is None) or (has_request_context() and current_user.is_authenticated and game.owner_user_id == current_user.id)):
        raise GameError('not_found', 404)
    return game


def new_game(owner_token, initial_seconds=None, increment_seconds=0, start_fen=chess.STARTING_FEN,
             mode='local', ai_engine=None, ai_level=None, player_color=None):
    if initial_seconds is not None and (type(initial_seconds) is not int or not 1 <= initial_seconds <= 10800):
        raise GameError('invalid_time')
    if type(increment_seconds) is not int or not 0 <= increment_seconds <= 180:
        raise GameError('invalid_increment')
    if initial_seconds is None and increment_seconds:
        raise GameError('invalid_increment')
    try:
        board = chess.Board(start_fen)
        if not board.is_valid():
            raise ValueError
    except (ValueError, TypeError):
        raise GameError('invalid_fen') from None
    if board.is_game_over(claim_draw=False):
        raise GameError('finished_position')
    current = utc_now()
    game = LocalGame(id=str(uuid4()), owner_token=owner_token, owner_user_id=current_user.id if has_request_context() and current_user.is_authenticated else None, mode=mode, ai_engine=ai_engine,
                     ai_level=ai_level, player_color=player_color, start_fen=board.fen(), fen=board.fen(),
                     initial_seconds=initial_seconds, increment_seconds=increment_seconds,
                     white_ms=initial_seconds * 1000 if initial_seconds is not None else None,
                     black_ms=initial_seconds * 1000 if initial_seconds is not None else None,
                     clock_started_at=current if initial_seconds is not None else None)
    db.session.add(game)
    db.session.commit()
    return game


def import_game(owner_token, text):
    try:
        start_fen, moves = parse_pgn(text)
    except ValueError as exc:
        raise GameError('invalid_pgn') from exc
    game = new_game(owner_token, start_fen=start_fen)
    for uci in moves:
        make_move(game.id, owner_token, uci, expected_version=game.version)
        db.session.refresh(game)
    return game


def active_clock(game, board, current):
    white, black = game.white_ms, game.black_ms
    if game.status == 'active' and game.clock_started_at is not None:
        started = game.clock_started_at.replace(tzinfo=timezone.utc) if game.clock_started_at.tzinfo is None else game.clock_started_at
        elapsed = max(0, int((current - started).total_seconds() * 1000))
        if board.turn == chess.WHITE:
            white = max(0, white - elapsed)
        else:
            black = max(0, black - elapsed)
    return white, black


def timeout_result(game, board, white, black):
    flagged_white = board.turn == chess.WHITE
    remaining = white if flagged_white else black
    if remaining is None or remaining > 0:
        return None
    winner = not board.turn
    # A flag loses unless the opponent has insufficient mating material.
    result = '1/2-1/2' if board.has_insufficient_material(winner) else ('0-1' if flagged_white else '1-0')
    return result


def settle_clock(game, board, current):
    white, black = active_clock(game, board, current)
    result = timeout_result(game, board, white, black)
    if result and game.status == 'active':
        game.white_ms, game.black_ms = white, black
        game.status, game.result, game.reason = 'finished', result, 'time_forfeit'
        game.clock_started_at = None
        game.version += 1
        db.session.commit()
    return white, black


def serialize(game, current=None, include_moves=True):
    board = from_game(game)
    current = current or utc_now()
    white, black = settle_clock(game, board, current)
    result = game.result
    moves = db.session.scalars(db.select(LocalMove).where(LocalMove.game_id == game.id).order_by(LocalMove.ply)).all() if include_moves else []
    piece_map = {chess.square_name(sq): p.symbol() for sq, p in board.piece_map().items()}
    captures = {'white': [], 'black': []}
    replay = chess.Board(game.start_fen)
    for entry in moves:
        move = chess.Move.from_uci(entry.uci)
        if replay.is_capture(move):
            captured = replay.piece_at(move.to_square)
            if replay.is_en_passant(move):
                captured = chess.Piece(chess.PAWN, not replay.turn)
            if captured:
                captures['white' if replay.turn else 'black'].append(captured.symbol())
        replay.push(move)
    return {'id': game.id, 'mode': game.mode, 'ai_engine': game.ai_engine, 'ai_level': game.ai_level,
            'player_color': game.player_color, 'status': game.status, 'result': result, 'reason': game.reason,
            'fen': board.fen(), 'start_fen': game.start_fen, 'turn': 'white' if board.turn else 'black',
            'pieces': piece_map, 'legal': {square: legal_moves(board, square) for square, piece in piece_map.items() if piece.isupper() == board.turn} if game.status == 'active' else {},
            'check': chess.square_name(board.king(board.turn)) if board.is_check() else None,
            'last_move': moves[-1].uci if moves else None, 'claims': claimable_draws(board) if game.status == 'active' else {},
            'white_ms': white, 'black_ms': black, 'initial_seconds': game.initial_seconds,
            'increment_seconds': game.increment_seconds, 'version': game.version,
            'captures': captures,
            'moves': [{'ply': item.ply, 'uci': item.uci, 'san': item.san, 'fen': item.fen,
                       'white_ms': item.white_ms, 'black_ms': item.black_ms} for item in moves]}


def make_move(game_id, owner_token, uci, expected_version):
    game = owner_game(game_id, owner_token)
    if game.status != 'active':
        raise GameError('game_finished', 409)
    if type(expected_version) is not int or expected_version != game.version:
        raise GameError('stale_state', 409)
    board = from_game(game)
    current = utc_now()
    white, black = settle_clock(game, board, current)
    if game.status != 'active':
        raise GameError('time_forfeit', 409)
    try:
        move = chess.Move.from_uci(uci)
    except (TypeError, ValueError):
        raise GameError('invalid_move') from None
    if move not in board.legal_moves:
        raise GameError('illegal_move')
    san = board.san(move)
    mover_white = board.turn
    board.push(move)
    if game.initial_seconds is not None:
        if mover_white:
            white += game.increment_seconds * 1000
        else:
            black += game.increment_seconds * 1000
    automatic = outcome(board)
    values = dict(fen=board.fen(), move_uci=(game.move_uci + ' ' + uci).strip(),
                  white_ms=white, black_ms=black,
                  clock_started_at=None if automatic or game.initial_seconds is None else current,
                  status='finished' if automatic else 'active',
                  result=automatic['result'] if automatic else None,
                  reason=automatic['reason'] if automatic else None,
                  version=game.version + 1, updated_at=current)
    changed = db.session.execute(update(LocalGame).where(LocalGame.id == game.id, LocalGame.version == expected_version, LocalGame.status == 'active').values(**values)).rowcount
    if changed != 1:
        db.session.rollback()
        raise GameError('stale_state', 409)
    db.session.add(LocalMove(game_id=game.id, ply=len(board.move_stack), uci=uci, san=san, fen=board.fen(), white_ms=white, black_ms=black))
    db.session.commit()
    db.session.refresh(game)
    return serialize(game, current)


def finish(game_id, owner_token, action, color=None, expected_version=None):
    game = owner_game(game_id, owner_token)
    if game.status != 'active':
        raise GameError('game_finished', 409)
    if type(expected_version) is not int or expected_version != game.version:
        raise GameError('stale_state', 409)
    board = from_game(game)
    white, black = settle_clock(game, board, utc_now())
    if game.status != 'active':
        raise GameError('time_forfeit', 409)
    if action == 'claim_draw':
        claims = claimable_draws(board)
        if not any(claims.values()):
            raise GameError('draw_not_claimable')
        result, reason = '1/2-1/2', 'threefold_repetition' if claims['threefold_repetition'] else 'fifty_moves'
    elif action == 'agree_draw':
        result, reason = '1/2-1/2', 'agreement'
    elif action == 'resign' and color in {'white', 'black'}:
        result, reason = ('0-1' if color == 'white' else '1-0'), 'resignation'
    else:
        raise GameError('invalid_action')
    changed = db.session.execute(update(LocalGame).where(LocalGame.id == game.id, LocalGame.version == expected_version, LocalGame.status == 'active').values(status='finished', result=result, reason=reason, white_ms=white, black_ms=black, clock_started_at=None, version=game.version + 1, updated_at=utc_now())).rowcount
    if changed != 1:
        db.session.rollback()
        raise GameError('stale_state', 409)
    db.session.commit()
    db.session.refresh(game)
    return serialize(game)
