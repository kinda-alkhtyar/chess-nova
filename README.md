# Chess Nova — Phase 03 (v0.3.0)

Chess Nova continues the [mandatory specification](promt.txt) with the official name established by the user. The Phase 01 foundation and Phase 02 local game remain available. Phase 03 adds computer play and educational analysis.

## Run

On Windows with Python 3.12 or 3.13, run setup.bat and run.bat, then open http://127.0.0.1:5000/play/computer. Manual setup:

    python -m venv .venv
    .venv/Scripts/python -m pip install -r requirements-dev.txt
    Copy-Item .env.example .env
    .venv/Scripts/python -m flask --app run:app db upgrade
    .venv/Scripts/python run.py

The **Nova Educational AI** works without Stockfish or Internet. Choose from Beginner, Easy, Intermediate, Advanced, or Expert; choose white, black, or random; request hints, undo, rematch, and resume a saved browser-session game. Finished games offer bounded move-by-move analysis, classifications, best-move suggestions, and an evaluation chart. Searches run in two background workers. Game-version checks prevent stale work from changing a new or rewound game.

**Stockfish is optional and not bundled.** Install an official UCI binary separately and set STOCKFISH_PATH to its executable path (or add it to PATH). The interface enables Stockfish only when the executable is present. The tested binary was official Stockfish 19 for Windows x86-64, kept only in ignored local test artifacts.

Local games at /play/local retain all Phase 02 rules, clocks, PGN/FEN and four themes. Both modes are bilingual and support desktop and mobile layouts. Guest games are tied to the same browser session; deleting its cookie loses UI access. The educational AI works locally; this is not yet a PWA or packaged desktop app. Accounts, online play, ratings and Phase 04 remain future work.

## Verify

    .venv/Scripts/python -m pytest -q
    .venv/Scripts/python -m pip check
    .venv/Scripts/python -m flask --app run:app db check
    .venv/Scripts/python scripts/chess_browser_check.py
    .venv/Scripts/python scripts/ai_browser_check.py

Playwright needs installed Edge or Chromium. scripts/browser_check.py covers the original pages and expects a separately running local server. Screenshots in artifacts/ are ignored by Git. See [Arabic guide](README_AR.md), [AI architecture](docs/PHASE03_AI_AR.md), [status](PROJECT_STATUS.md), and [license inventory](THIRD_PARTY_LICENSES.md).

Copy .env.example to .env. Production requires a secret key of at least 32 characters and HTTPS. Run migrations explicitly; application startup never silently creates tables. Stockfish and python-chess have GPL obligations that must be resolved before binary redistribution. No production deployment is claimed.
