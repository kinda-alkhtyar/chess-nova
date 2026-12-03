"""Bounded educational minimax with alpha-beta pruning.

Scores are centipawns from the side to move at each node. A deadline and node
budget make every search finite, even in tactical or repetitive positions.
"""
import time
import chess

VALUES = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 335,
          chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}
LEVELS = {
    'beginner': (1, .10, 800), 'easy': (2, .22, 2500),
    'intermediate': (2, .55, 6500), 'advanced': (3, 1.10, 18000),
    'expert': (4, 2.00, 38000),
}
MATE = 100000


class SearchLimit(Exception):
    pass


def _square_value(kind, square):
    file, rank = chess.square_file(square), chess.square_rank(square)
    center = 3.5 - max(abs(file - 3.5), abs(rank - 3.5))
    if kind == chess.PAWN:
        return int(rank * 5 + center * 4)
    if kind in (chess.KNIGHT, chess.BISHOP):
        return int(center * (12 if kind == chess.KNIGHT else 8))
    if kind == chess.ROOK:
        return int(rank * 2)
    if kind == chess.QUEEN:
        return int(center * 3)
    return int(-center * 5 if rank < 4 else center * 4)


# Explicit 64-square lookup tables keep evaluation cheap inside the search tree.
PIECE_SQUARE_TABLES = {
    kind: tuple(_square_value(kind, square) for square in chess.SQUARES)
    for kind in VALUES
}


def positional(piece, square):
    index = square if piece.color else chess.square_mirror(square)
    return PIECE_SQUARE_TABLES[piece.piece_type][index]


def evaluate(board):
    """Material + square placement + mobility + king safety, white positive."""
    if board.is_checkmate():
        return -MATE if board.turn else MATE
    if board.is_game_over(claim_draw=False):
        return 0
    score = 0
    for square, piece in board.piece_map().items():
        sign = 1 if piece.color else -1
        score += sign * (VALUES[piece.piece_type] + positional(piece, square))
    # Mobility counts attacks by non-pawn pieces without changing the board.
    for color in (chess.WHITE, chess.BLACK):
        sign = 1 if color else -1
        for kind in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
            for square in board.pieces(kind, color):
                score += sign * min(12, len(board.attacks(square))) * 2
        king = board.king(color)
        if king is not None:
            ring = board.attacks(king)
            threats = sum(board.is_attacked_by(not color, sq) for sq in ring)
            score -= sign * threats * 11
            if board.has_kingside_castling_rights(color) or board.has_queenside_castling_rights(color):
                score += sign * 12
    return score


def ordered(board, moves):
    """Search checks and valuable captures first for stronger pruning."""
    def key(move):
        victim = board.piece_at(move.to_square)
        if board.is_en_passant(move):
            victim = chess.Piece(chess.PAWN, not board.turn)
        attacker = board.piece_at(move.from_square)
        capture = 10 * VALUES[victim.piece_type] - VALUES[attacker.piece_type] if victim else 0
        return capture + (VALUES[move.promotion] if move.promotion else 0) + (40 if board.gives_check(move) else 0)
    return sorted(moves, key=key, reverse=True)


class Search:
    def __init__(self, seconds, max_nodes):
        self.deadline = time.monotonic() + seconds
        self.max_nodes = max_nodes
        self.nodes = 0

    def check_budget(self):
        self.nodes += 1
        if self.nodes > self.max_nodes or time.monotonic() >= self.deadline:
            raise SearchLimit

    def negamax(self, board, depth, alpha, beta, ply):
        self.check_budget()
        if board.is_checkmate():
            return -MATE + ply
        if board.is_game_over(claim_draw=False):
            return 0
        if depth <= 0:
            return evaluate(board) * (1 if board.turn else -1)
        best = -MATE * 2
        for move in ordered(board, board.legal_moves):
            board.push(move)
            value = -self.negamax(board, depth - 1, -beta, -alpha, ply + 1)
            board.pop()
            best = max(best, value)
            alpha = max(alpha, value)
            if alpha >= beta:
                break
        return best

    def root(self, board, depth):
        best_move, best_score = None, -MATE * 2
        alpha, beta = -MATE * 2, MATE * 2
        for move in ordered(board, board.legal_moves):
            self.check_budget()
            board.push(move)
            try:
                score = -self.negamax(board, depth - 1, -beta, -alpha, 1)
            finally:
                board.pop()
            if score > best_score:
                best_move, best_score = move, score
            alpha = max(alpha, score)
        return best_move, best_score


def choose(fen, level='intermediate', seconds=None):
    """Iterative deepening keeps the last fully searched legal move."""
    if level not in LEVELS:
        raise ValueError('invalid_level')
    board = chess.Board(fen)
    if board.is_game_over(claim_draw=False):
        return None
    depth, default_seconds, nodes = LEVELS[level]
    search = Search(min(seconds or default_seconds, default_seconds), nodes)
    fallback = next(iter(ordered(board, board.legal_moves)))
    chosen, score = fallback, evaluate(board) * (1 if board.turn else -1)
    for current_depth in range(1, depth + 1):
        try:
            move, value = search.root(board, current_depth)
        except SearchLimit:
            break
        if move is not None:
            chosen, score = move, value
    return {'uci': chosen.uci(), 'score_cp': int(score * (1 if board.turn else -1)),
            'depth': current_depth if search.nodes else 0, 'nodes': search.nodes}
