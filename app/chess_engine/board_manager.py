"""PGN/FEN conversion and replay helpers."""
import io
import chess
import chess.pgn


def from_game(game):
    board = chess.Board(game.start_fen)
    for uci in game.move_uci.split() if game.move_uci else []:
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            raise ValueError('Stored game contains an illegal move')
        board.push(move)
    return board


def pgn_text(game):
    board = chess.Board(game.start_fen)
    record = chess.pgn.Game()
    record.headers['Event'] = 'Chess Nova Local Game'
    record.headers['Site'] = 'Local'
    record.headers['White'] = 'White'
    record.headers['Black'] = 'Black'
    record.headers['Result'] = game.result or '*'
    if game.start_fen != chess.STARTING_FEN:
        record.setup(board)
    node = record
    for uci in game.move_uci.split() if game.move_uci else []:
        node = node.add_variation(chess.Move.from_uci(uci))
    return str(record)


def parse_pgn(text):
    if len(text.encode('utf-8')) > 256_000:
        raise ValueError('PGN is too large')
    record = chess.pgn.read_game(io.StringIO(text))
    if record is None or record.errors:
        raise ValueError('Invalid PGN')
    board = record.board()
    start_fen = board.fen()
    moves = []
    for move in record.mainline_moves():
        if move not in board.legal_moves:
            raise ValueError('Illegal PGN move')
        moves.append(move.uci())
        board.push(move)
    if len(moves) > 1000:
        raise ValueError('PGN has too many moves')
    return start_fen, moves
