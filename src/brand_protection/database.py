"""Safe environment-based configuration for the local PostgreSQL database."""

import ipaddress
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field


class DatabaseConfigurationError(ValueError):
    """Raised when required local database configuration is invalid."""


@dataclass(frozen=True, repr=False)
class DatabaseSettings:
    database: str
    user: str
    password: str = field(repr=False)
    host: str
    port: int

    def __repr__(self) -> str:
        return (
            "DatabaseSettings("
            f"database={self.database!r}, user={self.user!r}, "
            "password='********', "
            f"host={self.host!r}, port={self.port!r})"
        )

    def connection_kwargs(self) -> dict[str, str | int]:
        return {
            "dbname": self.database,
            "user": self.user,
            "password": self.password,
            "host": self.host,
            "port": self.port,
        }


_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,62}\Z")


def load_database_settings(
    environ: Mapping[str, str] | None = None,
) -> DatabaseSettings:
    """Validate explicit local-only connection settings without logging secrets."""
    values = os.environ if environ is None else environ
    database = _required_value(values, "POSTGRES_DB")
    user = _required_value(values, "POSTGRES_USER")
    password = _required_value(values, "POSTGRES_PASSWORD")
    host = _required_value(values, "POSTGRES_HOST")
    raw_port = _required_value(values, "POSTGRES_PORT")

    for name, value in (("POSTGRES_DB", database), ("POSTGRES_USER", user)):
        if not _IDENTIFIER.fullmatch(value):
            raise DatabaseConfigurationError(
                f"{name} must be a PostgreSQL identifier of at most 63 characters"
            )

    normalized_host = host.lower()
    if normalized_host == "localhost":
        normalized_host = "127.0.0.1"
    else:
        try:
            address = ipaddress.ip_address(normalized_host)
        except ValueError as error:
            raise DatabaseConfigurationError(
                "POSTGRES_HOST must identify the local machine"
            ) from error
        if not address.is_loopback:
            raise DatabaseConfigurationError(
                "POSTGRES_HOST must identify the local machine"
            )

    try:
        port = int(raw_port)
    except ValueError as error:
        raise DatabaseConfigurationError(
            "POSTGRES_PORT must be an integer from 1 to 65535"
        ) from error
    if not 1 <= port <= 65535:
        raise DatabaseConfigurationError(
            "POSTGRES_PORT must be an integer from 1 to 65535"
        )

    return DatabaseSettings(
        database=database,
        user=user,
        password=password,
        host=normalized_host,
        port=port,
    )


def _required_value(values: Mapping[str, str], name: str) -> str:
    value = values.get(name, "").strip()
    if not value:
        raise DatabaseConfigurationError(f"{name} is required")
    return value
