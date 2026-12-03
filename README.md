# CHESS ARENA — Phase 01 (v0.1.0)

Educational supervisor: Eng. Hasan Hajjar. The mandatory specification is [promt.txt](promt.txt). This release completes Foundation & UI Design only; it is not the final V1.0 game.

## Run on Windows

Install Python 3.12 or 3.13, then run setup.bat followed by run.bat. Open http://127.0.0.1:5000. Stop with Ctrl+C. Setup requires Internet; runtime pages and assets do not. Tested here on Python 3.13.0 / Windows with Edge.

Manual commands (PowerShell):

    python -m venv .venv
    .venv/Scripts/python -m pip install -r requirements-dev.txt
    Copy-Item .env.example .env
    .venv/Scripts/python -m flask --app run:app db upgrade
    .venv/Scripts/python run.py

## Delivered

Flask application factory, main/API Blueprints, service/repository separation, SQLAlchemy, Alembic migrations, SQLite foundation schema, PostgreSQL connection configuration, CSRF, secure production cookies, CSP, rate limits and error pages. Five pages: overview, game-mode roadmap, chess essentials, preferences and project roadmap. Arabic defaults to RTL; English uses LTR. Original local SVG assets, four board themes, light/dark mode and reduced motion. Language and appearance persist per browser in the database, keyed by an opaque ID in a signed session cookie. Clearing cookies creates a new preference identity; no account or cross-device synchronization is implied.

The board is explicitly a design preview. No fake live players, ratings or matches are displayed. Authentication, gameplay, AI, online multiplayer, PWA, desktop and deployment belong to later phases. LoginManager and SocketIO extensions are initialized for subsequent phases; no authentication or game event handlers are exposed.

## Verify

    .venv/Scripts/python -m pytest --cov=app --cov-report=term-missing
    .venv/Scripts/python -m pip check
    .venv/Scripts/python -m flask --app run:app check-db
    .venv/Scripts/python -m flask --app run:app db check

With the local server running and Edge installed (or playwright install chromium):

    .venv/Scripts/python scripts/browser_check.py
    .venv/Scripts/python scripts/package.py

See [Arabic guide](README_AR.md), [architecture](docs/ARCHITECTURE.md), and [actual test report](docs/TEST_REPORT.md). Exact direct and transitive versions are locked in requirements files. Resolve upgrades in a clean virtual environment and rerun checks before changing pins.

## Configuration

Copy .env.example to .env. APP_ENV accepts development, testing or production. DATABASE_URL defaults to instance/chess_arena.db and accepts postgresql+psycopg:// URLs. A PostgreSQL driver is installed; no PostgreSQL server was available for integration testing. Production requires a random SECRET_KEY of at least 32 characters and HTTPS. Development creates a local random key in instance/.secret_key; it is excluded from distribution. Never expose the Flask development server publicly. Rate limiting uses process-local memory in this phase; distributed deployment requires a shared store and an appropriate server. No production deployment is claimed.

Always run migrations explicitly; application startup never silently creates tables. Use db migrate only when models intentionally change, inspect the generated migration, then db upgrade. Back up the database before upgrades; db downgrade base deletes Phase 01 tables and is for disposable test databases only.

The source archive excludes virtual environments, databases, secrets and screenshots. Later phases should extend this codebase rather than rebuild it.

## Phase 01 acceptance review

See PROJECT_STATUS.md and docs/PHASE01_REVIEW.md for the reviewed scope. Run .venv/Scripts/python scripts/visual_audit.py for the isolated visual matrix (temporary database, automatic loopback port, Edge or installed Playwright Chromium). Evidence is written to artifacts/phase01-audit; the runtime database is untouched.
