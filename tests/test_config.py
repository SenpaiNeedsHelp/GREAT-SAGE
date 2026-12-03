from pathlib import Path

import pytest
import yaml

from brand_protection.config import (
    ConfigurationError,
    load_config,
)

PROJECT_ROOT = Path(__file__).parents[1]
EXAMPLE_CONFIG = PROJECT_ROOT / "config" / "brand.example.yml"


def _write_config(tmp_path: Path, mutate: dict[str, object] | None = None) -> Path:
    config = yaml.safe_load(EXAMPLE_CONFIG.read_text(encoding="utf-8"))
    if mutate:
        for path, value in mutate.items():
            section, key = path.split(".", maxsplit=1)
            config[section][key] = value
    path = tmp_path / "brand.yml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    return path


def test_loads_valid_development_configuration() -> None:
    config = load_config(EXAMPLE_CONFIG)
    assert config.project.mode == "development"
    assert config.brand.primary_domain == "example.com"


@pytest.mark.parametrize(
    "domain",
    [
        "",
        "https://example.test",
        "http://example.test",
        "example.test/path",
        "example.test?query=1",
        " example.test",
        "example.test ",
    ],
)
def test_rejects_unsafe_primary_domains(tmp_path: Path, domain: str) -> None:
    with pytest.raises(ConfigurationError):
        load_config(_write_config(tmp_path, {"brand.primary_domain": domain}))


@pytest.mark.parametrize(
    "setting",
    [
        "allow_port_scanning",
        "allow_vulnerability_scanning",
        "allow_authentication_attempts",
        "allow_form_submission",
        "allow_captcha_bypass",
    ],
)
def test_rejects_prohibited_safety_settings(tmp_path: Path, setting: str) -> None:
    with pytest.raises(ConfigurationError, match="prohibited safety settings"):
        load_config(_write_config(tmp_path, {f"safety.{setting}": True}))


def test_development_disables_page_capture_and_live_collection() -> None:
    config = load_config(EXAMPLE_CONFIG)
    assert config.monitoring.page_capture_enabled is False
    assert config.safety.allow_live_collection is False
    assert config.collection.has_live_collection_enabled() is False


def test_refuses_live_collection_for_example_domain(tmp_path: Path) -> None:
    config_path = _write_config(
        tmp_path,
        {
            "project.mode": "authorised-live",
            "project.live_collection_authorised": True,
            "project.real_domain_configured": True,
            "safety.development_mode": False,
            "safety.allow_live_collection": True,
            "collection.dns_enabled": True,
        },
    )
    with pytest.raises(ConfigurationError, match="authorised real domain"):
        load_config(config_path)


def test_refuses_live_collection_for_test_domain(tmp_path: Path) -> None:
    config_path = _write_config(
        tmp_path,
        {
            "project.mode": "authorised-live",
            "project.live_collection_authorised": True,
            "project.real_domain_configured": True,
            "brand.primary_domain": "candidate.test",
            "safety.development_mode": False,
            "safety.allow_live_collection": True,
            "collection.dns_enabled": True,
        },
    )
    with pytest.raises(ConfigurationError, match="authorised real domain"):
        load_config(config_path)
