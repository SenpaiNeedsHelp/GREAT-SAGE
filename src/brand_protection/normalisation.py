"""Offline domain normalisation and synthetic fixture parsing."""

import json
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import idna

from brand_protection.models import CandidateDomain


class FixtureError(ValueError):
    """Raised when a local fixture is missing or is not explicitly synthetic."""


def canonicalize_domain(value: object) -> tuple[str | None, list[str]]:
    """Return an IDNA ASCII domain and errors without making network requests."""
    if not isinstance(value, str):
        return None, ["domain must be a string"]

    domain = value.strip()
    if not domain:
        return None, ["domain must not be empty"]
    if any(character.isspace() for character in domain):
        return None, ["domain must not contain whitespace"]
    if "://" in domain:
        return None, ["URL schemes are not allowed"]
    if any(character in domain for character in ("/", "?", "#", "@", ":")):
        return None, [
            "paths, queries, fragments, credentials, and ports are not allowed"
        ]

    if domain.endswith("."):
        domain = domain[:-1]
    if not domain:
        return None, ["domain must not be empty"]
    if domain.endswith("."):
        return None, ["domain must not contain multiple trailing dots"]

    try:
        canonical = (
            idna.encode(
                domain,
                uts46=True,
                std3_rules=True,
            )
            .decode("ascii")
            .lower()
        )
    except (idna.IDNAError, UnicodeError):
        return None, ["domain is not a valid IDNA domain name"]
    return canonical, []


def load_synthetic_fixture(
    path: str | Path,
    legitimate_domains: Sequence[str] = (),
) -> list[CandidateDomain]:
    """Load a local JSON fixture only when its metadata marks it synthetic."""
    return normalize_candidates(
        load_synthetic_records(path),
        legitimate_domains,
    )


def load_synthetic_records(path: str | Path) -> list[object]:
    """Return original fixture records after validating synthetic metadata."""
    fixture_path = Path(path)
    try:
        payload = json.loads(
            fixture_path.read_text(encoding="utf-8"),
            parse_constant=_reject_nonstandard_json_constant,
        )
    except OSError as error:
        raise FixtureError(f"Could not read fixture file: {fixture_path}") from error
    except (json.JSONDecodeError, ValueError) as error:
        raise FixtureError(f"Fixture is not valid JSON: {fixture_path.name}") from error

    if not isinstance(payload, Mapping):
        raise FixtureError("Fixture must contain a JSON object")
    metadata = payload.get("metadata")
    records = payload.get("records")
    if not isinstance(metadata, Mapping) or metadata.get("synthetic") is not True:
        raise FixtureError('Fixture metadata must declare "synthetic": true')
    if not isinstance(records, list):
        raise FixtureError("Fixture records must be a JSON array")
    return records


def _reject_nonstandard_json_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant: {value}")


def _as_text(value: Any, field_name: str, errors: list[str]) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    errors.append(f"{field_name} must be a string")
    return None


def _discovered_at(value: Any, errors: list[str]) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            errors.append("discovered_at must be an ISO-8601 timestamp")
            return datetime.now(timezone.utc)
    else:
        errors.append("discovered_at must be an ISO-8601 timestamp")
        return datetime.now(timezone.utc)

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        errors.append("discovered_at must include a timezone")
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def normalize_candidates(
    records: Sequence[object],
    legitimate_domains: Sequence[str] = (),
) -> list[CandidateDomain]:
    """Parse records, preserve invalid entries, and deterministically deduplicate."""
    legitimate: set[str] = set()
    for domain in legitimate_domains:
        canonical, canonical_errors = canonicalize_domain(domain)
        if canonical is not None and not canonical_errors:
            legitimate.add(canonical)

    unique: dict[str, CandidateDomain] = {}
    malformed: list[tuple[int, CandidateDomain]] = []

    for index, record in enumerate(records):
        errors: list[str] = []
        if not isinstance(record, Mapping):
            malformed.append(
                (
                    index,
                    CandidateDomain(
                        domain=str(record),
                        validation_errors=["record must be an object"],
                    ),
                )
            )
            continue

        raw_domain = record.get("domain", "")
        canonical, domain_errors = canonicalize_domain(raw_domain)
        errors.extend(domain_errors)
        if isinstance(raw_domain, str):
            display_domain = raw_domain.strip()
        else:
            display_domain = "" if raw_domain is None else str(raw_domain)
        normalized_domain = canonical if canonical is not None else display_domain

        permutation_type = _as_text(
            record.get("permutation_type"), "permutation_type", errors
        )
        source = _as_text(record.get("source"), "source", errors)
        synthetic_value = record.get("synthetic", False)
        if not isinstance(synthetic_value, bool):
            errors.append("synthetic must be a boolean")
            synthetic_value = False
        synthetic = synthetic_value or bool(
            canonical is not None and canonical.endswith(".test")
        )

        candidate = CandidateDomain(
            domain=normalized_domain,
            permutation_type=permutation_type,
            source=source,
            discovered_at=_discovered_at(record.get("discovered_at"), errors),
            synthetic=synthetic,
            is_legitimate=canonical in legitimate if canonical is not None else False,
            validation_errors=errors,
        )

        if canonical is None:
            malformed.append((index, candidate))
            continue
        if canonical in unique:
            previous = unique[canonical]
            merged_errors = list(
                dict.fromkeys(previous.validation_errors + candidate.validation_errors)
            )
            unique[canonical] = previous.model_copy(
                update={
                    "synthetic": previous.synthetic or candidate.synthetic,
                    "is_legitimate": previous.is_legitimate or candidate.is_legitimate,
                    "validation_errors": merged_errors,
                }
            )
        else:
            unique[canonical] = candidate

    valid_candidates = [unique[key] for key in sorted(unique)]
    invalid_candidates = [
        item
        for _, item in sorted(malformed, key=lambda pair: (pair[1].domain, pair[0]))
    ]
    return valid_candidates + invalid_candidates
