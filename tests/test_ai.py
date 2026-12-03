import re
import time
import chess
import pytest
from app.ai import educational, stockfish_uci, jobs
from app.extensions import db
from app.services.local_games import GameError
from app.services import computer_games as games


def test_educational_levels_legal_and_bounded():
    board = chess.Board()
    for level in educational.LEVELS:
        start = time.monotonic()
        result = educational.choose(board.fen(), level)
        assert chess.Move.from_uci(result['uci']) in board.legal_moves
        assert result['nodes'] <= educational.LEVELS[level][2] + 1
        assert time.monotonic() - start < 4
    assert educational.choose('7k/8/8/8/8/8/8/K7 w - - 0 1') is None


def test_evaluation_material_and_mate():
    board = chess.Board()
    assert abs(educational.evaluate(board)) < 100
    board.remove_piece_at(chess.D8)
    assert educational.evaluate(board) > 700
    mate = chess.Board()
    for san in ['f3','e5','g4','Qh4#']:
        mate.push_san(san)
    assert educational.evaluate(mate) == -educational.MATE


def test_stockfish_absent_fallback(monkeypatch, app):
    monkeypatch.setattr(stockfish_uci, 'executable', lambda: None)
    assert not stockfish_uci.available()
    with pytest.raises(stockfish_uci.StockfishUnavailable):
        stockfish_uci.choose(chess.STARTING_FEN)
    with app.app_context():
        with pytest.raises(GameError, match='stockfish_unavailable'):
            games.create('owner', 'stockfish', 'easy', 'white')
        assert games.create('owner', 'educational', 'beginner', 'white')['mode'] == 'computer'


def test_computer_move_hint_undo_and_save(app):
    with app.app_context():
        owner = 'computer-owner'
        state = games.create(owner, 'educational', 'beginner', 'white')
        game_id = state['id']
        assert not state['thinking'] and state['player_color'] == 'white'
        assert games.request_hint(game_id, owner)['status'] == 'thinking'
        for _ in range(50):
            hint = games.hint_result(game_id, owner)
            if hint['status'] == 'ready':
                break
            time.sleep(.02)
        assert hint['status'] == 'ready'
        assert chess.Move.from_uci(hint['move']['uci']) in chess.Board().legal_moves
        state = games.human_move(game_id, owner, 'e2e4', 0)
        assert state['thinking'] and not state['legal']
        with pytest.raises(GameError, match='not_player_turn'):
            games.human_move(game_id, owner, 'e7e5', state['version'])
        for _ in range(100):
            state = games.poll(game_id, owner)
            if not state['thinking']:
                break
            time.sleep(.02)
        assert len(state['moves']) == 2
        assert not state['thinking'] and state['version'] == 2
        assert games.state(games.checked(game_id, owner))['fen'] == state['fen']
        state = games.undo(game_id, owner, state['version'])
        assert state['moves'] == [] and state['version'] == 3
        assert state['fen'] == chess.STARTING_FEN
        with pytest.raises(GameError, match='stale_state'):
            games.undo(game_id, owner, 2)
        with pytest.raises(GameError, match='not_found'):
            games.checked(game_id, 'other')
        jobs.cancel(game_id)


def test_black_initial_thinking_and_stale_job(app):
    with app.app_context():
        owner='black-owner'
        state=games.create(owner,'educational','beginner','black')
        game_id=state['id']
        assert state['thinking'] and state['legal']=={}
        for _ in range(100):
            state=games.poll(game_id,owner)
            if not state['thinking']:
                break
            time.sleep(.02)
        assert len(state['moves'])==1 and state['turn']=='black'
        old_version=state['version']
        chosen=next(moves[0]['uci'] for moves in state['legal'].values() if moves)
        state=games.human_move(game_id,owner,chosen,old_version)
        assert state['thinking']
        state=games.undo(game_id,owner,state['version'])
        assert state['version']>old_version and len(state['moves'])==1
        time.sleep(.15)
        assert len(games.poll(game_id,owner)['moves'])==1
        jobs.cancel(game_id)


def test_analysis_after_resign(app):
    with app.app_context():
        owner='analysis-owner'
        state=games.create(owner,'educational','beginner','white')
        game_id=state['id']
        state=games.human_move(game_id,owner,'e2e4',0)
        for _ in range(100):
            state=games.poll(game_id,owner)
            if not state['thinking']:
                break
            time.sleep(.02)
        state=games.resign(game_id,owner,state['version'])
        assert state['status']=='finished' and state['result']=='0-1'
        games.request_analysis(game_id,owner)
        for _ in range(200):
            result=games.analysis_result(game_id,owner)
            if result['status']=='ready':
                break
            time.sleep(.02)
        assert result['status']=='ready' and len(result['analysis'])==2
        assert result['analysis'][0]['best_uci']
        assert games.state(games.checked(game_id,owner))['analysis']==result['analysis']
        jobs.cancel(game_id)


def test_computer_api_and_local_isolation(app):
    client=app.test_client()
    token=re.search(r'name="csrf_token" value="([^"]+)"',client.get('/settings').text).group(1)
    headers={'X-CSRFToken':token}
    response=client.post('/api/v1/computer-games',json={'engine':'educational','level':'beginner','color':'white'},headers=headers)
    assert response.status_code==201
    game=response.json
    assert client.get('/api/v1/local-games/'+game['id']).status_code==404
    assert client.post('/api/v1/local-games/'+game['id']+'/moves',json={'uci':'e2e4','version':0},headers=headers).status_code==404
    assert client.get('/api/v1/computer-games/engines').json['educational']
    assert client.get('/play/computer').status_code==200
    assert client.post('/api/v1/computer-games/'+game['id']+'/moves',json={'uci':'e2e5','version':0},headers=headers).status_code==400


@pytest.mark.skipif(not stockfish_uci.available(), reason="Stockfish binary is optional")
def test_real_stockfish_uci_all_levels():
    board = chess.Board()
    for level in educational.LEVELS:
        result = stockfish_uci.choose(board.fen(), level)
        assert chess.Move.from_uci(result["uci"]) in board.legal_moves
        assert result["depth"] >= 1


def test_cancelled_job_does_not_apply(app):
    with app.app_context():
        owner = "cancel-owner"
        state = games.create(owner, "educational", "expert", "black")
        game_id = state["id"]
        jobs.cancel(game_id)
        assert jobs.get(game_id, "move") is None
        # Restoring a saved game reschedules the abandoned turn safely.
        for _ in range(150):
            state = games.poll(game_id, owner)
            if not state["thinking"]:
                break
            time.sleep(.02)
        assert len(state["moves"]) == 1
        jobs.cancel(game_id)


def test_computer_game_checkmate(app):
    from app.services.local_games import new_game
    board = chess.Board()
    for san in ["f3", "e5", "g4"]:
        board.push_san(san)
    with app.app_context():
        game = new_game("mate-owner", start_fen=board.fen(), mode="computer",
                        ai_engine="educational", ai_level="beginner", player_color="black")
        state = games.human_move(game.id, "mate-owner", "d8h4", 0)
        assert state["status"] == "finished"
        assert state["reason"] == "checkmate"
        assert state["result"] == "0-1"
