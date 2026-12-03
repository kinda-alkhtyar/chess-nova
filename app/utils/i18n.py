import json
from pathlib import Path
from flask import g

CATALOGS = {language: json.loads((Path(__file__).parents[1] / 'translations' / language / 'messages.json').read_text(encoding='utf-8')) for language in ('ar', 'en')}


def translate(key):
    return CATALOGS[getattr(g, 'preferences', {'language': 'ar'})['language']][key]
