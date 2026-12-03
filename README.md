# Chess Nova — Phase 04 (v0.4.0)

Chess Nova follows the [mandatory specification](promt.txt) with the official name established by the user. The Phase 01 foundation, Phase 02 local game and Phase 03 computer play remain available. Phase 04 adds durable user accounts, social features, privacy and account-owned game history.

## Run locally

On Windows with Python 3.12 or 3.13, run setup.bat and run.bat, then open http://127.0.0.1:5000. Manual setup:

    python -m venv .venv
    .venv/Scripts/python -m pip install -r requirements-dev.txt
    Copy-Item .env.example .env
    .venv/Scripts/python -m flask --app run:app db upgrade
    .venv/Scripts/python run.py

Register at /account/register. A guest can still play locally or against Nova Educational AI without signing in. Current guest games move into the account when that browser registers or signs in. The dashboard lists account games and links back to each game. Player search, friend requests, blocking, notifications, reports, profile, avatar, privacy, password change and four themes work in Arabic and English. The educational AI works without Stockfish or Internet; Stockfish remains optional and is not bundled.

## Production / Render

[render.yaml](render.yaml) configures a single Gunicorn web process and applies migrations on startup. Set APP_ENV=production, a secret of at least 32 characters and a **persistent PostgreSQL DATABASE_URL**. The app rejects production SQLite. It accepts Render-style postgres:// URLs. User data and sanitized avatars live in PostgreSQL, never Render's ephemeral local filesystem. The Blueprint does not provision or purchase a database. Render free PostgreSQL expires after 30 days, so choose a durable database before accepting real user accounts. Configure SMTP_HOST and SMTP_FROM (and credentials if needed) to deliver password reset links. Without SMTP, reset requests cannot be delivered. Memory rate limiting suits one process; multi-instance deployments need shared storage. Production PostgreSQL and SMTP delivery were not tested in this environment.

## Verify

    .venv/Scripts/python -m pytest -q
    .venv/Scripts/python -m pip check
    .venv/Scripts/python -m flask --app run:app db check
    .venv/Scripts/python scripts/chess_browser_check.py
    .venv/Scripts/python scripts/ai_browser_check.py
    .venv/Scripts/python scripts/accounts_browser_check.py

Playwright needs installed Edge or Chromium. scripts/browser_check.py covers the original pages and expects a separately running local server. Screenshots in artifacts/ are ignored by Git. See [Arabic guide](README_AR.md), [Phase 04 architecture](docs/PHASE04_ACCOUNTS_AR.md), [status](PROJECT_STATUS.md), and [license inventory](THIRD_PARTY_LICENSES.md). No production deployment is claimed. Online multiplayer and ELO are later phases.
