"""Read-only account API for future clients; session login and global CSRF still apply."""
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import or_, and_
from app.extensions import db, limiter
from app.models import User
from app.models.game import LocalGame
from app.models.social import FriendRequest, UserBlock, Notification

bp = Blueprint('account_api', __name__, url_prefix='/api/v1/account')

@bp.get('/me')
@login_required
def me():
    user=current_user
    return jsonify(id=user.id, username=user.username, display_name=user.display_name,
                   bio=user.bio, role=user.role, language=user.language, theme=user.theme,
                   appearance=user.appearance, reduced_motion=user.reduced_motion,
                   discoverable=user.discoverable, public_history=user.public_history,
                   allow_friend_requests=user.allow_friend_requests)

@bp.get('/games')
@login_required
def games():
    page=min(max(request.args.get('page',1,type=int) or 1,1),100000)
    rows=db.session.scalars(db.select(LocalGame).where(LocalGame.owner_user_id==current_user.id).order_by(LocalGame.updated_at.desc()).offset((page-1)*20).limit(20)).all()
    return jsonify(page=page, games=[dict(id=g.id,mode=g.mode,status=g.status,result=g.result,updated_at=g.updated_at.isoformat()) for g in rows])

@bp.get('/friends')
@login_required
def friends():
    rows=db.session.scalars(db.select(FriendRequest).where(or_(FriendRequest.sender_id==current_user.id,FriendRequest.receiver_id==current_user.id)).limit(100)).all()
    return jsonify(friends=[dict(id=r.id,sender_id=r.sender_id,receiver_id=r.receiver_id,status=r.status) for r in rows])

@bp.get('/notifications')
@login_required
def notifications():
    rows=db.session.scalars(db.select(Notification).where(Notification.user_id==current_user.id).order_by(Notification.created_at.desc()).limit(50)).all()
    return jsonify(notifications=[dict(id=r.id,kind=r.kind,message_key=r.message_key,is_read=r.is_read,created_at=r.created_at.isoformat()) for r in rows])

@bp.get('/players')
@login_required
@limiter.limit('30 per minute')
def players():
    query=(request.args.get('q') or '').strip()[:32]
    if len(query)<2:
        return jsonify(players=[])
    blocked_ids=db.select(UserBlock.blocked_id).where(UserBlock.blocker_id==current_user.id)
    blocked_by=db.select(UserBlock.blocker_id).where(UserBlock.blocked_id==current_user.id)
    rows=db.session.scalars(db.select(User).where(User.discoverable.is_(True),User.is_enabled.is_(True),User.id!=current_user.id,User.id.not_in(blocked_ids),User.id.not_in(blocked_by),User.username.contains(query,autoescape=True)).limit(20)).all()
    return jsonify(players=[dict(id=u.id,username=u.username,display_name=u.display_name) for u in rows])
