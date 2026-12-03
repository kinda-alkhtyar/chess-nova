# Changelog

## 0.3.0 — Phase 03, Artificial Intelligence

- Added a standalone educational Minimax/Alpha-Beta engine with piece-square tables, mobility, king safety, move ordering, and bounded five-level search.
- Added optional Stockfish 19 UCI integration with level-specific depth/time limits.
- Added computer matches, hints, undo, rematch, saved-game resume, and bounded post-game analysis.
- Added bilingual gaming UI, thinking indicator, evaluation bar/chart, responsive four-theme browser coverage.
- Preserved local gameplay and added stale-job cancellation and game-version guards.


## 0.2.0 — Phase 02, Chess Nova

- Adopted Chess Nova as the official name while preserving the Phase 01 foundation.
- Added python-chess local gameplay with server validation, official rules, results and clock increments.
- Added durable games, replay, captures, promotion, FEN/PGN, SVG pieces and bilingual responsive board.
- Added click, drag, touch, auto flip, optional sound and focus mode.
- Added core regression tests and Playwright gameplay and theme checks.

## 0.1.0 — Phase 01

- Added Flask factory, Blueprints and service/repository architecture.
- Added migrated SQLite schema and PostgreSQL connection configuration.
- Added Arabic/English UI, original local SVG previews, four themes and persistent preferences.
- Added security headers, CSRF, rate limiting, health checks and localized errors.
- Added migration, route, persistence, security and browser checks.
- Gameplay and subsequent phases remain explicitly planned.

## Phase 01 stability review

- Fixed health probes failing before their handler when a returning browser has saved preferences and the database is unavailable.
- Improved mobile typography, touch targets, theme swatches, light-mode focus contrast and keyboard skip navigation.
- Honoured reduced-motion preferences for hover movement.
- Added regression coverage and an isolated bilingual, four-theme browser audit.
- Preserved existing schema, routes, preferences and Phase 01 scope.

## 0.4.0 — Phase 04 Users & Database

- Added secure account creation, sign-in/out, SMTP-based reset, profile, sanitized database avatars, account preferences, privacy and role-guarded reports.
- Linked saved local and computer games to accounts while retaining guest play; added dashboard history and statistics.
- Added player search, friend requests, blocking, notifications and read-only account API.
- Added additive migrations, PostgreSQL production requirement and Render configuration.
- Added account tests and bilingual Playwright audit.
