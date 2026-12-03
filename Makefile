.PHONY: help setup check test coverage lint format format-check type-check compose-check db-up db-down db-status db-current db-upgrade db-downgrade import-fixture clean

help:
	@printf '%s\n' \
	  'setup         Create .venv and install project/dev dependencies' \
	  'check         Check system tools and environment status' \
	  'test          Run the unit test suite' \
	  'coverage      Run tests with a coverage report' \
	  'lint          Run Ruff checks' \
	  'format        Format Python files with Black' \
	  'format-check  Check Black formatting without modifying files' \
	  'type-check    Run mypy on src' \
	  'compose-check Validate Docker Compose configuration' \
	  'db-up         Start the local PostgreSQL service' \
	  'db-down       Stop the PostgreSQL service without removing its volume' \
	  'db-status     Show PostgreSQL container status' \
	  'db-current    Show the current Alembic revision' \
	  'db-upgrade    Upgrade the local database to the latest revision' \
	  'db-downgrade  Downgrade the local database to the base revision' \
	  'import-fixture Import the local synthetic fixture' \
	  'clean         Remove generated Python caches and coverage files only'

setup:
	./scripts/setup.sh

check:
	./scripts/check_environment.sh

test:
	.venv/bin/pytest -v

coverage:
	.venv/bin/pytest --cov=brand_protection --cov-report=term-missing

lint:
	.venv/bin/ruff check .

format:
	.venv/bin/black .

format-check:
	.venv/bin/black --check .

type-check:
	.venv/bin/mypy src

compose-check:
	docker compose config

db-up:
	docker compose up -d

db-down:
	docker compose down

db-status:
	docker compose ps

db-current:
	.venv/bin/alembic current

db-upgrade:
	.venv/bin/alembic upgrade head

db-downgrade:
	.venv/bin/alembic downgrade base

import-fixture:
	.venv/bin/python -m brand_protection.cli import-fixture data/fixtures/dnstwist-sample.json

clean:
	find src tests -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage coverage.xml
