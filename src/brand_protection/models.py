"""Small typed data model for candidate domains."""

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field


class CandidateDomain(BaseModel):
    """A candidate domain record, including validation findings."""

    model_config = ConfigDict(extra="forbid")

    domain: str
    permutation_type: str | None = None
    source: str | None = None
    discovered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    synthetic: bool = False
    is_legitimate: bool = False
    validation_errors: list[str] = Field(default_factory=list)
