# Foundation architecture

The scope follows Phase 01 through Phase 03 in promt.txt. Chess Nova uses python-chess in app/chess_engine as the move authority. app/services/local_games.py validates moves, clocks and results; app/api/games.py exposes session-bound local game endpoints; app/models/game.py stores games and move history. Computer games reuse the durable game state with a separate API; app/ai contains the educational engine, optional Stockfish UCI adapter, and bounded background jobs. Sockets, desktop and deployment remain future phases.

Request flow: Browser → Main Blueprint / CSRF → Preference service → Repository → SQLAlchemy → SQLite (or configured PostgreSQL).

## Ownership

- app/config.py evaluates environment per factory invocation. Tests override configuration without global application objects.
- app/extensions.py owns unbound extensions and SQLite foreign-key enforcement. app/models owns schema.
- app/routes/main.py owns form/HTTP flow. Services validate allowed settings. Repositories own database transactions.
- Translations are complete JSON catalogs; templates use identical keys. The board remains LTR in both languages.
- Flask-Migrate owns schema history. Tests apply actual migrations, not create_all shortcuts.
- /api/v1/health probes the migrated preferences table and returns 200 or 503, without exposing exception details.
- Local runtime data lives in instance; no runtime data belongs in source archives.

## Data dictionary

| Table / column | Type | Constraints / purpose |
| --- | --- | --- |
| users.id | Integer | Primary key |
| users.username | String(32) | Unique, indexed, not null |
| users.email | String(254) | Unique, not null |
| users.password_hash | String(256) | Not null; reserved for Phase 04 hashed credentials |
| users.role | String(16) | Check: player, moderator, administrator |
| users.created_at | timezone DateTime | UTC creation timestamp |
| visitor_preferences.id | String(36) | Primary key; random opaque browser ID |
| visitor_preferences.language | String(2) | Check: ar or en |
| visitor_preferences.theme | String(16) | Check: luxury, wood, emerald, neon |
| visitor_preferences.appearance | String(5) | Check: dark or light |
| visitor_preferences.reduced_motion | Boolean | Not null |
| visitor_preferences.updated_at | timezone DateTime | UTC creation/update timestamp |

No artificial relationship is introduced between guest preferences and future users. Add authenticated user settings with a foreign key in Phase 04 and an explicit guest-to-user merge policy. No account seed or default administrator is created.

## Security boundaries

Signed HttpOnly SameSite=Lax cookies identify browser preferences; they are not user authentication. POST forms require CSRF tokens, inputs are allowlisted, redirects use endpoint allowlists, and templates escape text. Production configuration requires a strong secret and enables Secure cookies/HSTS. Actual production serving and HTTPS setup belong to delivery. Socket origins retain the library same-origin default; no game socket events exist yet. Database configuration supports PostgreSQL syntax but backend integration is unverified until a server is provisioned.

## Current AI phase

See [Phase 03 AI guide](PHASE03_AI_AR.md) for search, UCI, task/version boundaries, analysis and licensing. Phase 04 accounts remain unstarted.

## Component diagram

```mermaid
flowchart LR
 Browser --> Blueprint
 Blueprint --> Service
 Service --> Repository
 Repository --> SQLAlchemy
 SQLAlchemy --> Database[(SQLite or PostgreSQL)]
 Factory --> Blueprint
 Factory --> Extensions
```

## Foundation ERD

```mermaid
erDiagram
 users {
  int id PK
  string username UK
  string email UK
  string password_hash
  string role
  datetime created_at
 }
 visitor_preferences {
  string id PK
  string language
  string theme
  string appearance
  boolean reduced_motion
  datetime updated_at
 }
```
