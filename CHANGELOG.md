# Changelog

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
