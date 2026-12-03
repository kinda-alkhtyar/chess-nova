"""python-chess is the sole authority for legal moves and automatic results."""
import chess


def outcome(board):
    result = board.outcome(claim_draw=False)
    if not result:
        return None
    return {'result': result.result(), 'reason': result.termination.name.lower()}


def claimable_draws(board):
    return {
        'threefold_repetition': board.can_claim_threefold_repetition(),
        'fifty_moves': board.can_claim_fifty_moves(),
    }


def legal_moves(board, square):
    try:
        source = chess.parse_square(square)
    except (TypeError, ValueError):
        return []
    return [{'uci': move.uci(), 'to': chess.square_name(move.to_square),
             'promotion': chess.piece_symbol(move.promotion) if move.promotion else None}
            for move in board.legal_moves if move.from_square == source]
