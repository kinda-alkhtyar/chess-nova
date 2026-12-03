"""Optional Stockfish UCI subprocess. No binary is bundled with Chess Nova."""
import os
import shutil
from pathlib import Path
import chess
import chess.engine
from .educational import LEVELS


class StockfishUnavailable(RuntimeError):
    pass


def executable():
    candidate = os.environ.get('STOCKFISH_PATH') or shutil.which('stockfish')
    if not candidate or not Path(candidate).is_file():
        return None
    return candidate


def available():
    return executable() is not None


def choose(fen, level='intermediate', seconds=None):
    if level not in LEVELS:
        raise ValueError('invalid_level')
    binary = executable()
    if not binary:
        raise StockfishUnavailable('stockfish_unavailable')
    board = chess.Board(fen)
    if board.is_game_over(claim_draw=False):
        return None
    index = list(LEVELS).index(level)
    budget = min(seconds or LEVELS[level][1], LEVELS[level][1])
    engine = chess.engine.SimpleEngine.popen_uci(binary, timeout=4)
    try:
        options = {}
        if 'Threads' in engine.options:
            options['Threads'] = 1
        if 'Hash' in engine.options:
            options['Hash'] = 16
        if 'UCI_LimitStrength' in engine.options and 'UCI_Elo' in engine.options:
            options['UCI_LimitStrength'] = True
            minimum = engine.options['UCI_Elo'].min or 1320
            maximum = engine.options['UCI_Elo'].max or 3190
            options['UCI_Elo'] = min(maximum, max(minimum, [1320, 1500, 1850, 2250, 2800][index]))
        if options:
            engine.configure(options)
        info = engine.analyse(board, chess.engine.Limit(time=budget, depth=[2, 4, 8, 12, 18][index]), info=chess.engine.INFO_SCORE | chess.engine.INFO_PV | chess.engine.INFO_BASIC)
        pv = info.get('pv') or []
        if not pv:
            return None
        score = info['score'].white().score(mate_score=100000) if info.get('score') else 0
        return {'uci': pv[0].uci(), 'score_cp': score, 'depth': info.get('depth', 0), 'nodes': info.get('nodes', 0)}
    except (chess.engine.EngineError, chess.engine.EngineTerminatedError, OSError) as exc:
        raise StockfishUnavailable('stockfish_failed') from exc
    finally:
        try:
            engine.quit()
        except Exception:
            engine.close()
