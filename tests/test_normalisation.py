import json
import socket
from datetime import timezone
from pathlib import Path

from pytest import MonkeyPatch

from brand_protection.normalisation import (
    FixtureError,
    canonicalize_domain,
    load_synthetic_fixture,
    normalize_candidates,
)

PROJECT_ROOT = Path(__file__).parents[1]
FIXTURE_PATH = PROJECT_ROOT / "data" / "fixtures" / "dnstwist-sample.json"


def test_converts_domain_to_lowercase() -> None:
    canonical, errors = canonicalize_domain("EXAMPLE-LOGIN.TEST")
    assert canonical == "example-login.test"
    assert errors == []


def test_removes_one_trailing_dns_dot() -> None:
    canonical, errors = canonicalize_domain("example.test..")
    assert canonical is None
    assert errors
    canonical, errors = canonicalize_domain("example.test.")
    assert canonical == "example.test"
    assert errors == []


def test_deduplicates_case_insensitive_domains() -> None:
    candidates = normalize_candidates(
        [{"domain": "Example.test"}, {"domain": "example.TEST"}]
    )
    assert [candidate.domain for candidate in candidates] == ["example.test"]


def test_marks_only_exact_legitimate_domains() -> None:
    candidates = normalize_candidates(
        [{"domain": "example.com"}, {"domain": "sub.example.com"}],
        legitimate_domains=["example.com"],
    )
    assert candidates[0].is_legitimate is True
    assert candidates[1].is_legitimate is False


def test_test_domain_is_marked_synthetic() -> None:
    candidate = normalize_candidates([{"domain": "candidate.test"}])[0]
    assert candidate.synthetic is True


def test_unicode_and_punycode_domains_have_same_canonical_form() -> None:
    unicode_domain, unicode_errors = canonicalize_domain("bücher.test")
    punycode_domain, punycode_errors = canonicalize_domain("xn--bcher-kva.test")
    assert unicode_domain == punycode_domain == "xn--bcher-kva.test"
    assert unicode_errors == punycode_errors == []


def test_malformed_records_are_preserved_with_validation_errors() -> None:
    candidates = normalize_candidates([{"domain": "https://bad.test/path"}])
    assert len(candidates) == 1
    assert candidates[0].domain == "https://bad.test/path"
    assert candidates[0].validation_errors


def test_missing_optional_fields_receive_safe_defaults() -> None:
    candidate = normalize_candidates([{"domain": "simple.test"}])[0]
    assert candidate.permutation_type is None
    assert candidate.source is None
    assert candidate.synthetic is True


def test_output_order_is_deterministic() -> None:
    records = [{"domain": "z.test"}, {"domain": "b.test"}, {"domain": "a.test"}]
    assert [item.domain for item in normalize_candidates(records)] == [
        "a.test",
        "b.test",
        "z.test",
    ]


def test_timestamps_are_timezone_aware_utc() -> None:
    candidate = normalize_candidates([{"domain": "time.test"}])[0]
    assert candidate.discovered_at.tzinfo is timezone.utc
    assert candidate.discovered_at.utcoffset().total_seconds() == 0


def test_fixture_is_synthetic_and_contains_expected_record_shapes() -> None:
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    assert fixture["metadata"]["synthetic"] is True
    assert any("dns" in record for record in fixture["records"])
    assert any("permutation_type" not in record for record in fixture["records"])
    assert any(record["domain"] == "example.com" for record in fixture["records"])
    assert any("xn--" in record["domain"] for record in fixture["records"])
    assert any("://" in record["domain"] for record in fixture["records"])


def test_loads_and_normalizes_only_marked_synthetic_fixture() -> None:
    candidates = load_synthetic_fixture(FIXTURE_PATH, ["example.com"])
    by_domain = {candidate.domain: candidate for candidate in candidates}
    assert by_domain["example.com"].is_legitimate is True
    assert by_domain["example-login.test"].synthetic is True
    assert (
        sum(candidate.domain == "example-login.test" for candidate in candidates) == 1
    )
    assert any(candidate.validation_errors for candidate in candidates)


def test_rejects_fixture_without_synthetic_metadata(tmp_path: Path) -> None:
    path = tmp_path / "fixture.json"
    path.write_text(
        json.dumps({"metadata": {"synthetic": False}, "records": []}),
        encoding="utf-8",
    )
    try:
        load_synthetic_fixture(path)
    except FixtureError as error:
        assert '"synthetic": true' in str(error)
    else:
        raise AssertionError("non-synthetic fixture should be rejected")


def test_rejects_malformed_json_fixture(tmp_path: Path) -> None:
    path = tmp_path / "fixture.json"
    path.write_text('{"metadata": NaN, "records": []}', encoding="utf-8")
    try:
        load_synthetic_fixture(path)
    except FixtureError as error:
        assert "not valid JSON" in str(error)
    else:
        raise AssertionError("non-standard JSON should be rejected")


def test_rejects_fixture_with_wrong_top_level_structure(tmp_path: Path) -> None:
    path = tmp_path / "fixture.json"
    path.write_text("[]", encoding="utf-8")
    try:
        load_synthetic_fixture(path)
    except FixtureError as error:
        assert "JSON object" in str(error)
    else:
        raise AssertionError("fixture arrays should be rejected")


def test_normalisation_requires_no_network(monkeypatch: MonkeyPatch) -> None:
    def fail_network(*args: object, **kwargs: object) -> None:
        raise AssertionError("network access is not allowed")

    monkeypatch.setattr(socket, "create_connection", fail_network)
    candidate = normalize_candidates([{"domain": "offline.test"}])[0]
    assert candidate.domain == "offline.test"
