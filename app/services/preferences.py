"""Validate settings independently of form and repository implementations."""
from uuid import uuid4
from app.repositories.preferences import find_preference, save_preference

DEFAULTS = dict(language='ar', theme='luxury', appearance='dark', reduced_motion=False)
CHOICES = dict(language={'ar', 'en'}, theme={'luxury', 'wood', 'emerald', 'neon'}, appearance={'dark', 'light'})


def get_preferences(visitor_id):
    row = find_preference(visitor_id)
    return {key: getattr(row, key) for key in DEFAULTS} if row else DEFAULTS.copy()


def update_preferences(visitor_id, values):
    if set(values) - set(DEFAULTS):
        raise ValueError('Unknown preference')
    for key, options in CHOICES.items():
        if key in values and values[key] not in options:
            raise ValueError('Invalid preference')
    if 'reduced_motion' in values and not isinstance(values['reduced_motion'], bool):
        raise ValueError('Invalid reduced_motion')
    visitor_id = visitor_id or str(uuid4())
    save_preference(visitor_id, values)
    return visitor_id
