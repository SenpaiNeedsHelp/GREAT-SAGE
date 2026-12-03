"""Safe loading and validation for the local brand configuration."""

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from brand_protection.normalisation import canonicalize_domain


class ConfigurationError(ValueError):
    """Raised when configuration is invalid or an unsafe action is requested."""


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProjectSettings(StrictModel):
    name: str
    mode: Literal["development", "authorised-live"]
    live_collection_authorised: bool
    real_domain_configured: bool


class BrandSettings(StrictModel):
    name: str
    primary_domain: str
    legitimate_domains: list[str] = Field(min_length=1)
    legitimate_subdomains: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)

    @field_validator("primary_domain", mode="before")
    @classmethod
    def validate_primary_domain(cls, value: Any) -> str:
        return _validated_config_domain(value, "primary_domain")

    @field_validator("legitimate_domains", "legitimate_subdomains", mode="before")
    @classmethod
    def validate_domain_lists(cls, values: Any) -> Any:
        if not isinstance(values, list):
            return values
        return [
            _validated_config_domain(value, "domain list entry") for value in values
        ]


class MonitoringSettings(StrictModel):
    timezone: str
    page_capture_enabled: bool
    maximum_page_loads_per_candidate: int = Field(ge=0)


class CollectionSettings(StrictModel):
    certificate_transparency_enabled: bool
    rdap_enabled: bool
    dns_enabled: bool
    http_enabled: bool
    dnstwist_live_execution_enabled: bool

    def has_live_collection_enabled(self) -> bool:
        return any(self.model_dump().values())


class SafetySettings(StrictModel):
    development_mode: bool
    allow_live_collection: bool
    allow_port_scanning: bool
    allow_service_enumeration: bool
    allow_vulnerability_scanning: bool
    allow_exploit_testing: bool
    allow_authentication_attempts: bool
    allow_form_submission: bool
    allow_captcha_bypass: bool
    allow_file_downloads: bool
    allow_contacting_domain_owners: bool
    allow_takedown_requests: bool


class AppConfig(StrictModel):
    project: ProjectSettings
    brand: BrandSettings
    monitoring: MonitoringSettings
    collection: CollectionSettings
    safety: SafetySettings

    @model_validator(mode="after")
    def validate_safety_gates(self) -> "AppConfig":
        prohibited = {
            name: value
            for name, value in self.safety.model_dump().items()
            if name not in {"development_mode", "allow_live_collection"} and value
        }
        if prohibited:
            names = ", ".join(sorted(prohibited))
            raise ValueError(f"prohibited safety settings must remain false: {names}")

        if self.project.mode == "development":
            if not self.safety.development_mode:
                raise ValueError("development mode must be enabled")
            if self.monitoring.page_capture_enabled:
                raise ValueError("page capture must remain disabled in development")

        live_requested = (
            self.project.live_collection_authorised
            or self.project.real_domain_configured
            or self.safety.allow_live_collection
            or self.collection.has_live_collection_enabled()
        )
        if live_requested:
            ensure_live_collection_allowed(self)
        return self


def _validated_config_domain(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field_name} must be a non-empty domain name")
    if any(character.isspace() for character in value):
        raise ValueError(f"{field_name} must not contain whitespace")
    if value.endswith("/"):
        raise ValueError(f"{field_name} must not have a trailing slash")
    canonical, errors = canonicalize_domain(value)
    if errors or canonical is None:
        raise ValueError(f"{field_name} must be a valid domain name without a URL")
    return canonical


def ensure_live_collection_allowed(config: AppConfig) -> None:
    """Raise unless every explicit live-collection safety condition is met."""
    domain = config.brand.primary_domain
    if config.project.mode != "authorised-live":
        raise ConfigurationError("live collection requires authorised-live mode")
    if not config.project.live_collection_authorised:
        raise ConfigurationError("live collection requires explicit authorisation")
    if not config.project.real_domain_configured:
        raise ConfigurationError("live collection requires a configured real domain")
    if not config.safety.allow_live_collection:
        raise ConfigurationError("live collection is disabled by the safety setting")
    if (
        not domain
        or domain in {"example.com", "www.example.com", "localhost"}
        or domain.endswith(".test")
    ):
        raise ConfigurationError("live collection requires an authorised real domain")
    if config.safety.development_mode:
        raise ConfigurationError("live collection is unavailable in development mode")
    if config.monitoring.page_capture_enabled:
        raise ConfigurationError("page capture is not permitted by this safety gate")
    if config.collection.has_live_collection_enabled() is False:
        raise ConfigurationError(
            "no live collection source has been explicitly enabled"
        )
    if any(
        value
        for name, value in config.safety.model_dump().items()
        if name not in {"development_mode", "allow_live_collection"}
    ):
        raise ConfigurationError("prohibited active-testing settings must remain false")


def load_config(path: str | Path) -> AppConfig:
    """Load YAML with safe parsing and return validated settings."""
    config_path = Path(path)
    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ConfigurationError(
            f"Could not read configuration file: {config_path}"
        ) from error
    except yaml.YAMLError as error:
        raise ConfigurationError(
            f"Invalid YAML configuration in: {config_path.name}"
        ) from error

    if not isinstance(raw, dict):
        raise ConfigurationError("Configuration must contain a YAML mapping")
    try:
        return AppConfig.model_validate(raw)
    except ValidationError as error:
        messages = [
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
            for item in error.errors(include_input=False, include_context=False)
        ]
        raise ConfigurationError(
            "Configuration validation failed: " + "; ".join(messages)
        ) from error
