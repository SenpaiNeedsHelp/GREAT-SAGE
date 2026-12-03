"""Command-line entry point for offline synthetic fixture ingestion."""

import argparse
import sys
from collections.abc import Sequence

import psycopg

from brand_protection.config import ConfigurationError
from brand_protection.database import (
    DatabaseConfigurationError,
    load_database_settings,
)
from brand_protection.normalisation import FixtureError
from brand_protection.storage.postgres import (
    FixtureImportError,
    ImportSummary,
    import_synthetic_fixture,
)


def _format_summary(summary: ImportSummary) -> str:
    return "\n".join(
        (
            f"Source records: {summary.source_records}",
            f"Valid records: {summary.valid_records}",
            f"Malformed records: {summary.malformed_records}",
            f"New candidates: {summary.new_candidates}",
            f"Existing candidates: {summary.existing_candidates}",
            f"Legitimate domains: {summary.legitimate_domains}",
            f"Discovery events created: {summary.discovery_events_created}",
            f"Processing errors recorded: {summary.processing_errors_recorded}",
            f"Synthetic mode: {str(summary.synthetic_mode).lower()}",
            f"Network requests: {summary.network_requests}",
        )
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m brand_protection.cli",
        description="Import a local, explicitly synthetic JSON fixture.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    fixture_parser = commands.add_parser(
        "import-fixture",
        help="validate and store a synthetic fixture in local PostgreSQL",
    )
    fixture_parser.add_argument("fixture", help="path to the local JSON fixture")
    fixture_parser.add_argument(
        "--config",
        default="config/brand.example.yml",
        help="development brand configuration (default: %(default)s)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    if arguments.command != "import-fixture":
        return 2

    try:
        settings = load_database_settings()
        summary = import_synthetic_fixture(
            arguments.fixture,
            arguments.config,
            settings,
        )
    except (
        ConfigurationError,
        DatabaseConfigurationError,
        FixtureError,
        FixtureImportError,
    ) as error:
        print(f"Import refused: {error}", file=sys.stderr)
        return 2
    except psycopg.Error as error:
        error_code = error.sqlstate or "connection error"
        print(
            f"Database import failed ({error_code}); the transaction was rolled back.",
            file=sys.stderr,
        )
        return 1

    print(_format_summary(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
