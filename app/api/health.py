from flask import Blueprint, jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.extensions import db

bp = Blueprint('api', __name__, url_prefix='/api/v1')

@bp.get('/health')
def health():
    try:
        db.session.execute(text('SELECT COUNT(*) FROM visitor_preferences'))
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify(status='unavailable', database='unavailable', phase=4), 503
    return jsonify(status='ok', database='ok', phase=4, version='0.4.0')
