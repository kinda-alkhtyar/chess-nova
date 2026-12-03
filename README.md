# Chess Nova — Phase 02 (v0.2.0)

Educational supervisor: Eng. Hasan Hajjar. [promt.txt](promt.txt) remains the project specification; Chess Nova is the official name. Phase 01 foundation is preserved and Phase 02 adds a real local chess game.

## Run on Windows

Install Python 3.12 or 3.13, then run setup.bat and run.bat. Open http://127.0.0.1:5000/play/local. Manual PowerShell setup:

    python -m venv .venv
    .venv/Scripts/python -m pip install -r requirements-dev.txt
    Copy-Item .env.example .env
    .venv/Scripts/python -m flask --app run:app db upgrade
    .venv/Scripts/python run.py

The existing Flask factory, Blueprints, SQLAlchemy, SQLite/PostgreSQL configuration, migrations, bilingual UI, four themes, settings and security controls remain. The local board uses python-chess for legal moves and results. Play on one device by click, drag, or touch. It supports castling, en passant, promotion, checkmate, stalemate, automatic and claimable draws, resignation and agreed draws. Server-validated clocks offer presets and increments. Games save in the database, resume in the same browser session, and support replay, FEN copying and PGN import/export. Original SVG pieces, optional synthesized sounds, automatic board flip and focus mode are included.

Local games belong to an opaque browser session, with no account or cross-device sync. If the cookie is removed, previous games are not accessible through the UI. Timed games continue on the server while the page is closed. AI, accounts, online play, ratings, PWA and desktop distribution are later phases.

## Verify

    .venv/Scripts/python -m pytest -q
    .venv/Scripts/python -m pip check
    .venv/Scripts/python -m flask --app run:app db check
    .venv/Scripts/python scripts/browser_check.py
    .venv/Scripts/python scripts/chess_browser_check.py

The browser scripts require installed Edge or Playwright Chromium; browser_check.py expects an already running local server. chess_browser_check.py starts its own. Screenshots are saved under artifacts/ and excluded from Git. See [Arabic guide](README_AR.md), [architecture](docs/ARCHITECTURE.md), and [status](PROJECT_STATUS.md).

Copy .env.example to .env. Production requires a random SECRET_KEY of at least 32 characters and HTTPS. Development creates a local random key in instance/.secret_key. Do not expose the Flask development server publicly. Run migrations explicitly; application startup never silently creates tables. No production deployment is claimed.
