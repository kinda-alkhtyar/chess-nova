"""Bounded background searches; stale game versions can never apply a result."""
from concurrent.futures import ThreadPoolExecutor
from threading import Lock, Event
from uuid import uuid4
from . import educational, stockfish_uci

EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix='chess-ai')
LOCK = Lock()
JOBS = {}


def search(fen, engine, level):
    if engine == 'stockfish':
        return stockfish_uci.choose(fen, level)
    return educational.choose(fen, level)


def analyse(start_fen, moves, engine, stop=None):
    import chess
    board = chess.Board(start_fen)
    rows = []
    for ply, uci in enumerate(moves[:120], 1):
        if stop and stop.is_set():
            return []
        before = search(board.fen(), engine, 'easy')
        best_san = board.san(chess.Move.from_uci(before['uci'])) if before else None
        move = chess.Move.from_uci(uci)
        san = board.san(move)
        board.push(move)
        after = search(board.fen(), engine, 'easy') if not board.is_game_over() else None
        best = before['score_cp'] if before else 0
        played = after['score_cp'] if after else best
        loss = max(0, (best - played) if not board.turn else (played - best))
        label = 'blunder' if loss >= 250 else 'mistake' if loss >= 120 else 'inaccuracy' if loss >= 60 else 'good'
        rows.append({'ply': ply, 'san': san, 'score_cp': played, 'loss_cp': loss,
                     'classification': label, 'best_uci': before['uci'] if before else None, 'best_san': best_san})
    return rows


def submit(game_id, version, kind, *args):
    key = (game_id, kind)
    with LOCK:
        previous = JOBS.get(key)
        if previous and previous['version'] == version:
            return previous['id']
        if previous:
            previous['stop'].set()
            previous['future'].cancel()
        if len(JOBS) >= 32:
            for old_key, job in list(JOBS.items()):
                if job['future'].done():
                    JOBS.pop(old_key, None)
            if len(JOBS) >= 32:
                raise RuntimeError('ai_busy')
        stop = Event()
        future = EXECUTOR.submit(analyse, *args, stop) if kind == 'analysis' else EXECUTOR.submit(search, *args)
        job = {'id': str(uuid4()), 'version': version, 'future': future, 'stop': stop}
        JOBS[key] = job
        return job['id']


def get(game_id, kind):
    with LOCK:
        return JOBS.get((game_id, kind))


def cancel(game_id):
    with LOCK:
        for key in list(JOBS):
            if key[0] == game_id:
                old = JOBS.pop(key)
                old['stop'].set()
                old['future'].cancel()


def clear(game_id, kind):
    with LOCK:
        return JOBS.pop((game_id, kind), None)
