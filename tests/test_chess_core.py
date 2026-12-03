import io
from datetime import timedelta
import chess
import pytest
from flask_migrate import upgrade
from app import create_app
from app.extensions import db
from app.models.game import LocalGame, LocalMove
from app.services.local_games import new_game, make_move, finish, serialize, GameError, utc_now, import_game
from app.chess_engine.board_manager import from_game, pgn_text

@pytest.fixture
def owner(app):
    with app.app_context():
        yield 'test-owner'


def move(game, uci, who='test-owner'):
    state = make_move(game.id, who, uci, game.version)
    db.session.refresh(game)
    return state


def test_opening_legal_moves_san_and_restore(owner):
    game = new_game(owner)
    assert len(serialize(game)['legal']['e2']) == 2
    for uci in ['e2e4','e7e5','g1f3','b8c6']:
        state = move(game, uci)
    assert state['moves'][-1]['san'] == 'Nc6'
    assert from_game(game).fen() == game.fen
    assert state['version'] == 4
    assert '1. e4 e5' in pgn_text(game)
    assert game.result is None


def test_illegal_moves_duplicate_and_owner(owner):
    game = new_game(owner)
    with pytest.raises(GameError, match='illegal_move'):
        make_move(game.id, owner, 'e2e5', 0)
    state = move(game,'e2e4')
    assert state['version'] == 1
    with pytest.raises(GameError, match='stale_state'):
        make_move(game.id, owner, 'e7e5', 0)
    with pytest.raises(GameError, match='not_found'):
        make_move(game.id, 'stranger','e7e5',1)
    assert db.session.scalar(db.select(db.func.count()).select_from(LocalMove)) == 1


def test_castling_and_en_passant(owner):
    game = new_game(owner)
    for uci in ['e2e4','a7a6','g1f3','a6a5','f1e2','b7b6','e1g1']:
        state = move(game,uci)
    assert state['pieces']['g1']=='K' and state['pieces']['f1']=='R'
    game = new_game(owner)
    for uci in ['e2e4','a7a6','e4e5','d7d5','e5d6']:
        state = move(game,uci)
    assert state['pieces']['d6']=='P' and 'd5' not in state['pieces']
    assert state['captures']['white']==['p']


def test_promotion_and_checkmate(owner):
    game = new_game(owner,start_fen='8/P7/8/8/8/8/7k/K7 w - - 0 1')
    state = move(game,'a7a8q')
    assert state['pieces']['a8']=='Q'
    game = new_game(owner)
    for uci in ['f2f3','e7e5','g2g4','d8h4']:
        state=move(game,uci)
    assert state['status']=='finished' and state['result']=='0-1' and state['reason']=='checkmate'
    with pytest.raises(GameError, match='game_finished'):
        make_move(game.id,owner,'e2e4',game.version)


def test_stalemate_and_insufficient_material(owner):
    game=new_game(owner,start_fen='7k/8/5K2/6Q1/8/8/8/8 w - - 0 1')
    state=move(game,'g5g6')
    assert state['status']=='finished' and state['reason']=='stalemate'
    game=new_game(owner,start_fen='7k/8/8/8/8/8/3p4/K1B5 w - - 0 1')
    state=move(game,'c1d2')
    assert state['status']=='finished' and state['reason']=='insufficient_material'


def test_threefold_claim_and_fivefold_auto(owner):
    game=new_game(owner)
    cycle=['g1f3','g8f6','f3g1','f6g8']
    for uci in cycle*2:
        state=move(game,uci)
    assert state['claims']['threefold_repetition']
    state=finish(game.id,owner,'claim_draw',expected_version=game.version)
    assert state['reason']=='threefold_repetition' and state['result']=='1/2-1/2'
    game=new_game(owner)
    for uci in cycle*4:
        state=move(game,uci)
    assert state['reason']=='fivefold_repetition'


def test_fifty_and_seventy_five(owner):
    game=new_game(owner,start_fen='8/8/8/8/8/7R/4k3/K7 w - - 99 1')
    state=move(game,'h3h4')
    assert state['claims']['fifty_moves']
    game=new_game(owner,start_fen='8/8/8/8/8/7R/4k3/K7 w - - 149 1')
    state=move(game,'h3h4')
    assert state['reason']=='seventyfive_moves'


def test_clocks_increment_and_flag(owner):
    game=new_game(owner,initial_seconds=60,increment_seconds=2)
    game.clock_started_at=utc_now()-timedelta(seconds=5)
    db.session.commit()
    state=move(game,'e2e4')
    assert 56000 <= state['white_ms'] <= 58000
    game.clock_started_at=utc_now()-timedelta(seconds=61)
    db.session.commit()
    with pytest.raises(GameError, match='time_forfeit'):
        make_move(game.id,owner,'e7e5',game.version)
    db.session.refresh(game)
    assert game.result=='1-0' and game.reason=='time_forfeit'


def test_resign_and_pgn_import(owner):
    game=new_game(owner)
    state=finish(game.id,owner,'resign',color='white',expected_version=0)
    assert state['result']=='0-1'
    with pytest.raises(GameError):
        finish(game.id,owner,'resign',color='black',expected_version=1)
    imported=import_game(owner,'[Event "Sample"]\n\n1. e4 e5 2. Nf3 Nc6 *')
    assert len(serialize(imported)['moves'])==4
    assert 'Nf3' in pgn_text(imported)


def test_api_two_browsers_and_csrf(app):
    a,b=app.test_client(),app.test_client()
    import re
    token=re.search(r'name="csrf_token" value="([^"]+)"',a.get('/settings').text).group(1)
    response=a.post('/api/v1/local-games',json={'initial_seconds':60,'increment_seconds':1},headers={'X-CSRFToken':token})
    assert response.status_code==201
    game=response.json
    assert b.get('/api/v1/local-games/'+game['id']).status_code==404
    assert a.post('/api/v1/local-games/'+game['id']+'/moves',json={'uci':'e2e4','version':0}).status_code==400
    result=a.post('/api/v1/local-games/'+game['id']+'/moves',json={'uci':'e2e4','version':0},headers={'X-CSRFToken':token})
    assert result.status_code==200
    assert result.json['moves'][0]['san']=='e4'
    assert a.get('/api/v1/local-games/'+game['id']+'/pgn').status_code==200
    assert len(a.get('/api/v1/local-games').json['games'])==1
    assert a.get('/play/local').status_code==200


@pytest.mark.parametrize('bad', [{'initial_seconds':0},{'increment_seconds':2},{'initial_seconds':'60'},{'initial_seconds':60,'increment_seconds':-1},{'start_fen':'wrong'}])
def test_invalid_setup(owner,bad):
    with pytest.raises(GameError):
        new_game(owner,**bad)


def test_agreed_draw(owner):
    game = new_game(owner)
    state = finish(game.id, owner, "agree_draw", expected_version=game.version)
    assert state["result"] == "1/2-1/2"
    assert state["reason"] == "agreement"
