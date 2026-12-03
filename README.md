# Autonomous Brand Protection Platform

A final-year project foundation for detecting potential phishing and brand-impersonation domains. Day 1 establishes a safe Python development environment and uses only local synthetic data.

## Day 1 scope

Implemented on Day 1: configuration loading and safety validation, a basic candidate-domain model, domain normalisation and deduplication, synthetic fixture parsing, and unit tests. Discovery, enrichment, scoring, storage integration, and the analyst web interface are not implemented.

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

`.env.example` contains development placeholders only. If you later need a local environment file, copy it manually:

```bash
cp .env.example .env
```

Do not commit `.env` or use the example password outside local development.

## PostgreSQL

Validate the Compose configuration:

```bash
docker compose config
```

If Docker is available, Compose validates successfully, and port 5432 is free, start the local PostgreSQL service:

```bash
docker compose up -d
docker compose ps
```

The database binds to `127.0.0.1` only. If port 5432 is already occupied, do not stop the existing service; review the port mapping and explicitly choose an available port.

On Linux, Docker socket access may require elevated privileges. Docker-group membership is comparable to root access; do not grant it automatically. Follow local administrator policy for Docker access.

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

Use `make format` to apply Black formatting. `make clean` removes generated Python caches and coverage files only.

## Project structure

- `src/brand_protection/`: configuration, data model, and normalisation.
- `config/`: example development configuration.
- `data/fixtures/`: synthetic-only fixture records.
- `data/raw/` and `data/processed/`: reserved for future data separation.
- `docs/`: requirements, safety, architecture, decisions, and project log.
- `scripts/`: read-only environment checks and repeatable venv setup.
- `tests/`: focused configuration and normalisation tests.

## Day 1 limitations and future authorised use

No live domain is configured. The fixture file is synthetic and is not the result of online discovery. No DNS, RDAP, Certificate Transparency, HTTP, or HTTPS collection is implemented. PostgreSQL is a development dependency, not an implemented application storage layer.

Before any future live collection, use a domain that you control or have explicit written authorisation to assess. Review the project safety requirements, set the domain and authorisation fields deliberately, and have the configuration reviewed. The current example configuration intentionally cannot authorise live collection. Do not treat `.test` data or `example.com` as evidence about real domains.

## Reopening this project

```bash
cd /home/tansang/Projects/autonomous-brand-protection
source .venv/bin/activate
```
