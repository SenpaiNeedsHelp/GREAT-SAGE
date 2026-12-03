"""Persistence for the local synthetic fixture pipeline."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import idna
import psycopg
from psycopg.types.json import Jsonb

from brand_protection.config import AppConfig, load_config
from brand_protection.database import DatabaseSettings
from brand_protection.models import CandidateDomain
from brand_protection.normalisation import (
    load_synthetic_records,
    normalize_candidates,
)


@dataclass(frozen=True)
class ImportSummary:
    source_records: int = 0
    valid_records: int = 0
    malformed_records: int = 0
    new_candidates: int = 0
    existing_candidates: int = 0
    legitimate_domains: int = 0
    discovery_events_created: int = 0
    processing_errors_recorded: int = 0
    synthetic_mode: bool = True
    network_requests: int = 0


@dataclass(frozen=True)
class PreparedRecord:
    raw_record: object
    candidate: CandidateDomain


class FixtureImportError(ValueError):
    """Raised when a fixture cannot be imported within the safety boundary."""


def import_synthetic_fixture(
    fixture_path: str | Path,
    config_path: str | Path,
    database: DatabaseSettings,
) -> ImportSummary:
    """Persist validated local fixture records in a single transaction."""
    records = load_synthetic_records(fixture_path)
    config = load_config(config_path)
    _require_development_config(config)
    prepared_records = prepare_fixture_records(
        records,
        config.brand.legitimate_domains,
    )

    new_candidates = 0
    existing_candidates = 0
    legitimate_domains = 0
    malformed_records = 0
    discovery_events_created = 0
    processing_errors_recorded = 0

    with psycopg.connect(
        dbname=database.database,
        user=database.user,
        password=database.password,
        host=database.host,
        port=database.port,
    ) as connection:
        with connection.cursor() as cursor:
            brand_id = _get_or_create_development_brand(cursor, config)
            for prepared in prepared_records:
                record = prepared.raw_record
                candidate = prepared.candidate
                if candidate.validation_errors:
                    _record_processing_error(cursor, record, candidate)
                    malformed_records += 1
                    processing_errors_recorded += 1
                    continue

                candidate_id, created = _insert_candidate(
                    cursor,
                    brand_id,
                    candidate,
                    record,
                )
                if created:
                    new_candidates += 1
                else:
                    existing_candidates += 1
                if candidate.is_legitimate:
                    legitimate_domains += 1
                _insert_discovery_event(cursor, candidate_id, candidate, record)
                discovery_events_created += 1

    return ImportSummary(
        source_records=len(records),
        valid_records=len(records) - malformed_records,
        malformed_records=malformed_records,
        new_candidates=new_candidates,
        existing_candidates=existing_candidates,
        legitimate_domains=legitimate_domains,
        discovery_events_created=discovery_events_created,
        processing_errors_recorded=processing_errors_recorded,
    )


def prepare_fixture_records(
    records: list[object],
    legitimate_domains: list[str],
) -> list[PreparedRecord]:
    """Normalize each source record independently while retaining its raw value."""
    return [
        PreparedRecord(
            raw_record=record,
            candidate=normalize_candidates([record], legitimate_domains)[0],
        )
        for record in records
    ]


def _require_development_config(config: AppConfig) -> None:
    if (
        config.project.mode != "development"
        or config.project.live_collection_authorised
        or config.project.real_domain_configured
        or config.safety.allow_live_collection
        or config.collection.has_live_collection_enabled()
        or config.monitoring.page_capture_enabled
    ):
        raise FixtureImportError(
            "fixture import requires development configuration with all "
            "collection and capture settings disabled"
        )


def _get_or_create_development_brand(cursor: Any, config: AppConfig) -> int:
    cursor.execute(
        """
        INSERT INTO brands (
            name, primary_domain, project_mode,
            live_collection_authorised, real_domain_configured
        )
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (primary_domain) DO NOTHING
        RETURNING id
        """,
        (
            config.brand.name,
            config.brand.primary_domain,
            config.project.mode,
            config.project.live_collection_authorised,
            config.project.real_domain_configured,
        ),
    )
    row = cursor.fetchone()
    if row is not None:
        return int(row[0])

    cursor.execute(
        """
        SELECT id, project_mode, live_collection_authorised,
               real_domain_configured
        FROM brands
        WHERE primary_domain = %s
        FOR UPDATE
        """,
        (config.brand.primary_domain,),
    )
    row = cursor.fetchone()
    if row is None:
        raise FixtureImportError("development brand was not available after insert")
    brand_id, project_mode, live_authorised, real_domain_configured = row
    if project_mode != "development" or live_authorised or real_domain_configured:
        raise FixtureImportError(
            "existing brand is not in safe development mode; refusing fixture import"
        )
    return int(brand_id)


def _insert_candidate(
    cursor: Any,
    brand_id: int,
    candidate: CandidateDomain,
    raw_record: object,
) -> tuple[int, bool]:
    domain = candidate.domain
    unicode_domain = idna.decode(domain.encode("ascii"))
    display_value = (
        raw_record.get("domain") if isinstance(raw_record, Mapping) else None
    )
    display_domain = display_value.strip() if isinstance(display_value, str) else domain
    cursor.execute(
        """
        INSERT INTO candidates (
            brand_id, canonical_domain, display_domain,
            unicode_domain, punycode_domain, is_legitimate, is_synthetic,
            first_seen_at, last_seen_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, TRUE, %s, %s)
        ON CONFLICT (brand_id, canonical_domain) DO NOTHING
        RETURNING id
        """,
        (
            brand_id,
            domain,
            display_domain,
            unicode_domain,
            domain,
            candidate.is_legitimate,
            candidate.discovered_at,
            candidate.discovered_at,
        ),
    )
    row = cursor.fetchone()
    if row is not None:
        return int(row[0]), True

    cursor.execute(
        """
        SELECT id
        FROM candidates
        WHERE brand_id = %s AND canonical_domain = %s
        """,
        (brand_id, domain),
    )
    row = cursor.fetchone()
    if row is None:
        raise FixtureImportError("candidate was not available after conflict")
    return int(row[0]), False


def _insert_discovery_event(
    cursor: Any,
    candidate_id: int,
    candidate: CandidateDomain,
    raw_record: object,
) -> None:
    permutation_type = (
        raw_record.get("permutation_type") if isinstance(raw_record, Mapping) else None
    )
    cursor.execute(
        """
        INSERT INTO discovery_events (
            candidate_id, source, permutation_type, discovered_at,
            raw_record, is_synthetic
        )
        VALUES (%s, 'synthetic_fixture', %s, %s, %s, TRUE)
        """,
        (
            candidate_id,
            permutation_type,
            candidate.discovered_at,
            Jsonb(raw_record),
        ),
    )


def _record_processing_error(
    cursor: Any,
    raw_record: object,
    candidate: CandidateDomain,
) -> None:
    cursor.execute(
        """
        INSERT INTO processing_errors (
            source, raw_record, error_code, error_message, processing_stage
        )
        VALUES ('synthetic_fixture', %s, 'invalid_record', %s, 'normalization')
        """,
        (Jsonb(raw_record), "; ".join(candidate.validation_errors)),
    )
