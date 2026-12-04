# Autonomous Brand Protection Platform

A final-year project for safely handling potential phishing and brand-impersonation domains. Sprint 1 established the Python foundation; Sprint 2 adds an offline synthetic-data pipeline to local PostgreSQL.

## Sprint 1 scope

Implemented in Sprint 1: configuration loading and safety validation, a basic candidate-domain model, domain normalisation and deduplication, synthetic fixture parsing, and focused unit tests.

## Sprint 2 scope

The project now includes a PostgreSQL schema managed by Alembic, local-only database configuration, and a transactional CLI for importing explicitly synthetic JSON fixtures. It stores candidates, synthetic discovery events, and malformed-record diagnostics. Live discovery, enrichment, scoring, and the analyst web interface remain unimplemented.

The project is in development mode. No project-controlled or explicitly authorised domain has been configured. `example.com` is used only as a reserved placeholder, and `.test` names are synthetic fixtures; neither is an authorised live target or evaluation data.

## Safety and authorisation

Live collection and page capture are disabled. The application does not make network requests. Do not use this project against any domain unless you control it or have explicit authorisation. Enabling future live collection requires explicit authorisation and all corresponding configuration safety gates. Port scanning, service enumeration, vulnerability scanning, exploit testing, authentication attempts, form submission, CAPTCHA bypass, downloads, automated contact, and takedown requests are out of scope.

## Ubuntu prerequisites

Required system tools: Git, Python 3.10 or later, `python3-pip`, `python3-venv`, curl, make, Docker Engine, and the Docker Compose plugin. PostgreSQL runs through Compose only; a host PostgreSQL server is not required. The PostgreSQL command-line client is optional.

Check the environment:

```bash
./scripts/check_environment.sh
```

Set up the Python virtual environment and install this package with development dependencies:

```bash
./scripts/setup.sh
source .venv/bin/activate
```

To install project dependencies separately after setup, use:

```bash
.venv/bin/python -m pip install -e '.[dev]'
```

## Configuration

Start from `config/brand.example.yml`. It deliberately points to `example.com` and leaves all collection flags disabled. Keep it in development mode unless an explicitly authorised, project-controlled domain has been configured and reviewed.

`.env.example` contains development placeholders only. Copy it manually and replace the example password with a local development password before database operations:

```bash
cp .env.example .env
# Edit .env and set POSTGRES_PASSWORD to a local development value.
set -a
. ./.env
set +a
```

The application requires all five `POSTGRES_*` variables and accepts only a loopback host. Database settings cannot enable collection. Do not commit `.env` or use the example password.

## PostgreSQL

Validate the Compose configuration:

```bash
docker compose config
```

If Docker is available and the configured host port is free, start the local PostgreSQL service:

```bash
docker compose up -d
docker compose ps
```

The database binds to `127.0.0.1` only. If the configured port is occupied, do not stop the existing service; review the port mapping and explicitly choose an available port.

On Linux, Docker socket access may require elevated privileges. Docker-group membership is comparable to root access; do not grant it automatically. Follow local administrator policy for Docker access.

Run database migrations only after loading the local environment and confirming that it targets the intended development database:

```bash
make db-current
.venv/bin/alembic history
make db-upgrade
make db-current
```

`make db-downgrade` removes this schema and its imported rows; use it only on a disposable database after confirming that the data can be discarded. Never use `docker compose down -v` to troubleshoot.

Import the hand-authored synthetic fixture:

```bash
.venv/bin/python -m brand_protection.cli import-fixture \
  data/fixtures/dnstwist-sample.json
```

The command requires the example development config by default and prints calculated record, candidate, event, and error totals. It explicitly reports `Synthetic mode: true` and `Network requests: 0`. Import is one transaction; malformed records are retained as processing errors and a fatal database failure rolls back the transaction.

Inspect the tables and counts with a read-only query:

```bash
docker compose exec -T postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c \
  "SELECT
     (SELECT count(*) FROM brands) AS brands,
     (SELECT count(*) FROM candidates) AS candidates,
     (SELECT count(*) FROM discovery_events) AS discovery_events,
     (SELECT count(*) FROM processing_errors) AS processing_errors,
     (SELECT count(*) FROM candidates WHERE is_synthetic) AS synthetic_candidates,
     (SELECT count(*) FROM candidates WHERE is_legitimate) AS legitimate_candidates;"
```

This query reads the database only; the fixture remains synthetic and is not the result of online discovery.

## Checks

```bash
make check
make test
make coverage
make lint
make format-check
make type-check
make compose-check
```

The PostgreSQL integration test uses a separate database whose name ends in `_test`. Set `ABP_TEST_POSTGRES_DB`, `ABP_TEST_POSTGRES_USER`, `ABP_TEST_POSTGRES_PASSWORD`, `ABP_TEST_POSTGRES_HOST`, and `ABP_TEST_POSTGRES_PORT` to enable it. The test creates a unique temporary schema, runs upgrade/downgrade/upgrade, checks constraints and types, imports temporary fixture data, and removes only its own schema. Without these variables the test is skipped.

Use `make format` to apply Black formatting. `make clean` removes generated Python caches and coverage files only.

## Project structure

- `src/brand_protection/`: configuration, data model, normalisation, database settings, migration, CLI, and storage.
- `config/`: example development configuration.
- `data/fixtures/`: synthetic-only fixture records.
- `data/raw/` and `data/processed/`: reserved for future data separation.
- `docs/`: requirements, safety, architecture, database design, decisions, and project log.
- `scripts/`: read-only environment checks and repeatable venv setup.
- `tests/`: focused configuration and normalisation tests.

## Day 1 limitations and future authorised use

No live domain is configured. The fixture file is synthetic and is not the result of online discovery. No DNS, RDAP, Certificate Transparency, HTTP, or HTTPS collection is implemented. PostgreSQL is local development storage only; the pipeline does not perform risk scoring, live discovery, enrichment, browser capture, or analyst workflows.

Before any future live collection, use a domain that you control or have explicit written authorisation to assess. Review the project safety requirements, set the domain and authorisation fields deliberately, and have the configuration reviewed. The current example configuration intentionally cannot authorise live collection. Do not treat `.test` data or `example.com` as evidence about real domains.

## Reopening this project

```bash
cd /home/tansang/Projects/autonomous-brand-protection
source .venv/bin/activate
```
