"""Database access only; no HTTP or presentation decisions."""
from app.extensions import db
from app.models import VisitorPreference


def find_preference(visitor_id):
    return db.session.get(VisitorPreference, visitor_id) if visitor_id else None


def save_preference(visitor_id, values):
    preference = find_preference(visitor_id)
    if preference is None:
        preference = VisitorPreference(id=visitor_id)
        db.session.add(preference)
    for key, value in values.items():
        setattr(preference, key, value)
    db.session.commit()
    return preference
