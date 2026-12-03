import json
import socket
from pathlib import Path

import psycopg
import pytest

from brand_protection.cli import main
from brand_protection.config import load_config
from brand_protection.storage.postgres import (
    _require_development_config,
    prepare_fixture_records,
)

PROJECT_ROOT = Path(__file__).parents[1]
EXAMPLE_CONFIG = PROJECT_ROOT / "config" / "brand.example.yml"


def test_prepares_valid_and_malformed_records_independently() -> None:
    records: list[object] = [
        {"domain": "Example.test"},
        {"domain": "example.test."},
        {},
        {"domain": "https://bad.test/path"},
        "not-an-object",
    ]
    prepared = prepare_fixture_records(records, ["example.com"])

    assert [item.candidate.domain for item in prepared] == [
        "example.test",
        "example.test",
        "",
        "https://bad.test/path",
        "not-an-object",
    ]
    assert prepared[0].candidate.validation_errors == []
    assert prepared[1].candidate.validation_errors == []
    assert prepared[2].candidate.validation_errors
    assert prepared[3].candidate.validation_errors
    assert prepared[4].candidate.validation_errors
    assert prepared[3].raw_record is records[3]
    assert prepared[4].raw_record is records[4]


def test_prepares_legitimate_match_exactly() -> None:
    prepared = prepare_fixture_records(
        [
            {"domain": "EXAMPLE.COM"},
            {"domain": "sub.example.com"},
        ],
        ["example.com"],
    )
    assert prepared[0].candidate.is_legitimate is True
    assert prepared[1].candidate.is_legitimate is False


def test_empty_fixture_preparation_is_empty() -> None:
    assert prepare_fixture_records([], ["example.com"]) == []


def test_record_preparation_does_not_make_network_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_network(*args: object, **kwargs: object) -> None:
        raise AssertionError("fixture preparation must remain offline")

    monkeypatch.setattr(socket, "create_connection", fail_network)
    prepared = prepare_fixture_records(
        [{"domain": "offline.test"}],
        ["example.com"],
    )
    assert prepared[0].candidate.domain == "offline.test"


def test_development_import_requires_disabled_collection() -> None:
    config = load_config(EXAMPLE_CONFIG)
    _require_development_config(config)


def test_fatal_database_error_returns_nonzero_without_leaking_password(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixture_path = tmp_path / "fixture.json"
    fixture_path.write_text(
        json.dumps({"metadata": {"synthetic": True}, "records": []}),
        encoding="utf-8",
    )
    for name, value in {
        "POSTGRES_DB": "brand_protection",
        "POSTGRES_USER": "brand_protection",
        "POSTGRES_PASSWORD": "never-display-this-secret",
        "POSTGRES_HOST": "127.0.0.1",
        "POSTGRES_PORT": "5432",
    }.items():
        monkeypatch.setenv(name, value)

    def fail_connection(**kwargs: object) -> None:
        raise psycopg.OperationalError("connection failed with supplied password")

    monkeypatch.setattr(
        "brand_protection.storage.postgres.psycopg.connect",
        fail_connection,
    )
    result = main(
        [
            "import-fixture",
            str(fixture_path),
            "--config",
            str(EXAMPLE_CONFIG),
        ]
    )

    captured = capsys.readouterr()
    assert result == 1
    assert "transaction was rolled back" in captured.err
    assert "never-display-this-secret" not in captured.err
    assert "supplied password" not in captured.err
