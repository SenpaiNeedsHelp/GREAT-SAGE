# Project Development Log

## Sprint 1 foundation

### Date

2026-12-03

### Work completed

Configuration validation and safety gates, candidate model, domain
normalisation/deduplication, synthetic fixture parsing, tests, local PostgreSQL
Compose service, and initial documentation.

### Evidence

- Commit: `e57c522` (`Add Day 1 brand protection foundation`).
- Initial baseline: 30 tests passed; 73% coverage.
- Ruff, Black, mypy, dependency check, and Compose configuration passed.
- `.env`, `.venv`, generated data, logs, and coverage output are ignored.
- The example configuration keeps live collection and page capture disabled.

## Sprint 2: ABP-9 through ABP-12

### Date

2026-12-03

### Work completed

- Documented the PostgreSQL entities, relationships, constraints, indexes,
  timestamp policy, synthetic indicators, deduplication, malformed-record
  handling, deferred work, and safety boundary.
- Added loopback-only environment-based PostgreSQL settings with password-safe
  representations and validation.
- Added the initial Alembic migration for brands, candidates, discovery events,
  and processing errors.
- Added a transactional CLI to import only explicitly synthetic local JSON
  fixtures. Invalid records are retained; network collection is not used.

### Database evidence

- Existing project container: healthy; bound to `127.0.0.1:5432`.
- Before migration, the project `brand_protection` database had no user tables.
- Applied revision: `0001_initial_schema`.
- A separate `_test` database passed migration upgrade, downgrade, and upgrade,
  schema inspection, foreign-key rejection, synthetic import, and rollback
  checks; its temporary schema and database were removed after verification.
- Imported fixture summary: 9 source records, 8 valid, 1 malformed, 6 new
  candidates, 2 existing/duplicate candidate records, 1 legitimate-domain
  record, 8 discovery events, and 1 processing error.
- Read-only counts after import: 1 brand, 6 candidates, 8 discovery events,
  1 processing error, 6 synthetic candidates, and 1 legitimate candidate.

### Verification

- `make test`: 52 passed, including the PostgreSQL integration test.
- Coverage: 78% (reported as-is; ABP-15 remains deferred).
- Ruff, Black, mypy, `pip check`, and `docker compose config`: passed.
- Live collection and page capture remain disabled; fixture import reported
  zero network requests.

### Known limitation

The regular user still lacks Docker socket access. The project container was
inspected and operated through explicitly approved `sudo -A` Docker commands;
Docker-group membership and socket permissions were not changed. `make check`
therefore remains blocked for the regular user.
