import pytest

from brand_protection.database import (
    DatabaseConfigurationError,
    load_database_settings,
)

VALID_SETTINGS = {
    "POSTGRES_DB": "brand_protection",
    "POSTGRES_USER": "brand_protection",
    "POSTGRES_PASSWORD": "test-secret-value",
    "POSTGRES_HOST": "127.0.0.1",
    "POSTGRES_PORT": "5432",
}


def test_loads_valid_local_database_configuration() -> None:
    settings = load_database_settings(VALID_SETTINGS)
    assert settings.database == "brand_protection"
    assert settings.user == "brand_protection"
    assert settings.host == "127.0.0.1"
    assert settings.port == 5432
    assert settings.connection_kwargs()["password"] == "test-secret-value"


@pytest.mark.parametrize(
    "missing_name",
    ["POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"],
)
def test_missing_required_values_are_reported_without_secrets(
    missing_name: str,
) -> None:
    values = VALID_SETTINGS | {missing_name: ""}
    with pytest.raises(DatabaseConfigurationError, match=missing_name) as error:
        load_database_settings(values)
    assert "test-secret-value" not in str(error.value)


@pytest.mark.parametrize("port", ["", "not-a-number", "0", "65536", "-1"])
def test_rejects_invalid_ports(port: str) -> None:
    with pytest.raises(DatabaseConfigurationError, match="POSTGRES_PORT"):
        load_database_settings(VALID_SETTINGS | {"POSTGRES_PORT": port})


def test_normalizes_localhost_to_ipv4_loopback() -> None:
    settings = load_database_settings(VALID_SETTINGS | {"POSTGRES_HOST": "localhost"})
    assert settings.host == "127.0.0.1"


def test_rejects_non_local_database_hosts() -> None:
    with pytest.raises(DatabaseConfigurationError, match="local machine"):
        load_database_settings(VALID_SETTINGS | {"POSTGRES_HOST": "db.example.net"})


def test_password_is_redacted_from_representation_and_errors() -> None:
    settings = load_database_settings(VALID_SETTINGS)
    assert "test-secret-value" not in repr(settings)
    assert "********" in repr(settings)

    with pytest.raises(DatabaseConfigurationError) as error:
        load_database_settings(VALID_SETTINGS | {"POSTGRES_PORT": "invalid"})
    assert "test-secret-value" not in str(error.value)


def test_explicit_settings_are_isolated_from_process_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("POSTGRES_DB", "unrelated_database")
    settings = load_database_settings(VALID_SETTINGS)
    assert settings.database == "brand_protection"
