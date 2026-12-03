import json
import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import create_engine, inspect
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import URL

from brand_protection.database import load_database_settings
from brand_protection.storage.postgres import (
    ImportSummary,
    import_synthetic_fixture,
)

PROJECT_ROOT = Path(__file__).parents[1]
ALEMBIC_CONFIG = PROJECT_ROOT / "alembic.ini"
EXAMPLE_CONFIG = PROJECT_ROOT / "config" / "brand.example.yml"
TEST_ENVIRONMENT_NAMES = {
    "database": "ABP_TEST_POSTGRES_DB",
    "user": "ABP_TEST_POSTGRES_USER",
    "password": "ABP_TEST_POSTGRES_PASSWORD",
    "host": "ABP_TEST_POSTGRES_HOST",
    "port": "ABP_TEST_POSTGRES_PORT",
}


@pytest.fixture
def migrated_test_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[tuple[dict[str, str], str, Config]]:
    test_values = {
        key: os.environ.get(environment_name, "")
        for key, environment_name in TEST_ENVIRONMENT_NAMES.items()
    }
    if not all(test_values.values()):
        pytest.skip("dedicated ABP_TEST_POSTGRES_* settings are not configured")
    if not test_values["database"].endswith("_test"):
        pytest.fail("ABP_TEST_POSTGRES_DB must end in '_test'")

    settings_values = {
        "POSTGRES_DB": test_values["database"],
        "POSTGRES_USER": test_values["user"],
        "POSTGRES_PASSWORD": test_values["password"],
        "POSTGRES_HOST": test_values["host"],
        "POSTGRES_PORT": test_values["port"],
    }
    settings = load_database_settings(settings_values)
    schema = f"abp_test_{uuid.uuid4().hex}"
    with psycopg.connect(**settings.connection_kwargs()) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))

    for name, value in settings_values.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("PGOPTIONS", f"-c search_path={schema}")
    config = Config(str(ALEMBIC_CONFIG))
    migrated = False
    try:
        command.upgrade(config, "head")
        migrated = True
        yield settings_values, schema, config
    finally:
        try:
            if migrated:
                command.downgrade(config, "base")
                command.upgrade(config, "head")
        finally:
            monkeypatch.delenv("PGOPTIONS", raising=False)
            with psycopg.connect(**settings.connection_kwargs()) as connection:
                connection.execute(
                    sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema))
                )


def test_migration_schema_and_synthetic_import(
    migrated_test_schema: tuple[dict[str, str], str, Config],
    tmp_path: Path,
) -> None:
    settings_values, schema, _config = migrated_test_schema
    settings = load_database_settings(
        {
            "POSTGRES_DB": settings_values["POSTGRES_DB"],
            "POSTGRES_USER": settings_values["POSTGRES_USER"],
            "POSTGRES_PASSWORD": settings_values["POSTGRES_PASSWORD"],
            "POSTGRES_HOST": settings_values["POSTGRES_HOST"],
            "POSTGRES_PORT": settings_values["POSTGRES_PORT"],
        }
    )
    engine = create_engine(
        URL.create(
            "postgresql+psycopg",
            username=settings.user,
            password=settings.password,
            host=settings.host,
            port=settings.port,
            database=settings.database,
        )
    )
    try:
        inspector = inspect(engine)
        assert {
            "brands",
            "candidates",
            "discovery_events",
            "processing_errors",
        }.issubset(inspector.get_table_names(schema=schema))

        candidate_uniques = inspector.get_unique_constraints(
            "candidates",
            schema=schema,
        )
        assert any(
            constraint["column_names"] == ["brand_id", "canonical_domain"]
            for constraint in candidate_uniques
        )
        candidate_fks = inspector.get_foreign_keys("candidates", schema=schema)
        assert any(
            foreign_key["referred_table"] == "brands" for foreign_key in candidate_fks
        )
        discovery_fks = inspector.get_foreign_keys(
            "discovery_events",
            schema=schema,
        )
        assert any(
            foreign_key["referred_table"] == "candidates"
            for foreign_key in discovery_fks
        )
        candidate_indexes = {
            index["name"]
            for index in inspector.get_indexes("candidates", schema=schema)
        }
        assert {
            "ix_candidates_canonical_domain",
            "ix_candidates_first_seen_at",
        }.issubset(candidate_indexes)
        error_indexes = {
            index["name"]
            for index in inspector.get_indexes("processing_errors", schema=schema)
        }
        assert {
            "ix_processing_errors_occurred_at",
            "ix_processing_errors_processing_stage",
        }.issubset(error_indexes)

        discovery_columns = {
            column["name"]: column["type"]
            for column in inspector.get_columns("discovery_events", schema=schema)
        }
        error_columns = {
            column["name"]: column["type"]
            for column in inspector.get_columns("processing_errors", schema=schema)
        }
        assert isinstance(discovery_columns["raw_record"], JSONB)
        assert isinstance(error_columns["raw_record"], JSONB)
        for table_name, column_name in (
            ("brands", "created_at"),
            ("brands", "updated_at"),
            ("candidates", "first_seen_at"),
            ("candidates", "created_at"),
            ("candidates", "updated_at"),
            ("discovery_events", "discovered_at"),
            ("discovery_events", "created_at"),
            ("processing_errors", "occurred_at"),
        ):
            columns = {
                column["name"]: column["type"]
                for column in inspector.get_columns(table_name, schema=schema)
            }
            assert columns[column_name].timezone is True
    finally:
        engine.dispose()

    with psycopg.connect(**settings.connection_kwargs()) as connection:
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            connection.execute("""
                INSERT INTO candidates (
                    brand_id, canonical_domain, display_domain, unicode_domain,
                    punycode_domain, is_legitimate, is_synthetic,
                    first_seen_at, last_seen_at
                )
                VALUES (
                    999999, 'orphan.test', 'orphan.test', 'orphan.test',
                    'orphan.test', FALSE, TRUE, now(), now()
                )
                """)

    fixture_path = tmp_path / "synthetic.json"
    fixture_path.write_text(
        json.dumps(
            {
                "metadata": {"synthetic": True},
                "records": [
                    {"domain": "Example-Login.test", "synthetic": True},
                    {"domain": "example-login.test.", "synthetic": True},
                    {"domain": "example.com", "synthetic": False},
                    {"domain": "https://malformed.test/path", "synthetic": True},
                ],
            }
        ),
        encoding="utf-8",
    )
    summary = import_synthetic_fixture(fixture_path, EXAMPLE_CONFIG, settings)
    assert summary == ImportSummary(
        source_records=4,
        valid_records=3,
        malformed_records=1,
        new_candidates=2,
        existing_candidates=1,
        legitimate_domains=1,
        discovery_events_created=3,
        processing_errors_recorded=1,
        synthetic_mode=True,
        network_requests=0,
    )

    empty_fixture = tmp_path / "empty.json"
    empty_fixture.write_text(
        json.dumps({"metadata": {"synthetic": True}, "records": []}),
        encoding="utf-8",
    )
    empty_summary = import_synthetic_fixture(
        empty_fixture,
        EXAMPLE_CONFIG,
        settings,
    )
    assert empty_summary == ImportSummary()

    with psycopg.connect(**settings.connection_kwargs()) as connection:
        row = connection.execute("""
            SELECT
                (SELECT count(*) FROM candidates),
                (SELECT count(*) FROM candidates WHERE is_synthetic),
                (SELECT count(*) FROM candidates WHERE is_legitimate),
                (SELECT count(*) FROM discovery_events),
                (SELECT count(*) FROM processing_errors),
                (SELECT discovered_at FROM discovery_events ORDER BY id LIMIT 1)
            """).fetchone()
    assert row is not None
    assert row[:5] == (2, 2, 1, 3, 1)
    assert row[5].utcoffset().total_seconds() == 0

    with psycopg.connect(**settings.connection_kwargs()) as connection:
        error_row = connection.execute("""
            SELECT raw_record, error_code, error_message, processing_stage
            FROM processing_errors
            """).fetchone()
    assert error_row == (
        {"domain": "https://malformed.test/path", "synthetic": True},
        "invalid_record",
        "URL schemes are not allowed",
        "normalization",
    )

    with psycopg.connect(**settings.connection_kwargs()) as connection:
        connection.execute("""
            CREATE FUNCTION reject_discovery_event() RETURNS trigger
            LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'test database failure';
            END;
            $$
            """)
        connection.execute("""
            CREATE TRIGGER reject_discovery_event
            BEFORE INSERT ON discovery_events
            FOR EACH ROW EXECUTE FUNCTION reject_discovery_event()
            """)
    failing_fixture = tmp_path / "failure.json"
    failing_fixture.write_text(
        json.dumps(
            {
                "metadata": {"synthetic": True},
                "records": [{"domain": "transaction-rollback.test"}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(psycopg.Error, match="test database failure"):
        import_synthetic_fixture(failing_fixture, EXAMPLE_CONFIG, settings)
    with psycopg.connect(**settings.connection_kwargs()) as connection:
        connection.execute("DROP TRIGGER reject_discovery_event ON discovery_events")
        connection.execute("DROP FUNCTION reject_discovery_event()")
        rollback_result = connection.execute("""
            SELECT count(*)
            FROM candidates
            WHERE canonical_domain = 'transaction-rollback.test'
            """).fetchone()
    assert rollback_result == (0,)
