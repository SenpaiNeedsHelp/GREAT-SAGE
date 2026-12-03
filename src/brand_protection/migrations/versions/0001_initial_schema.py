"""Create the initial synthetic pipeline schema.

Revision ID: 0001_initial_schema
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "brands",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("primary_domain", sa.Text(), nullable=False, unique=True),
        sa.Column("project_mode", sa.String(length=32), nullable=False),
        sa.Column(
            "live_collection_authorised",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "real_domain_configured",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "primary_domain = lower(primary_domain)",
            name="ck_brands_primary_domain_lowercase",
        ),
        sa.CheckConstraint(
            "project_mode IN ('development', 'authorised-live')",
            name="ck_brands_project_mode",
        ),
    )
    op.create_table(
        "candidates",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("brand_id", sa.BigInteger(), nullable=False),
        sa.Column("canonical_domain", sa.Text(), nullable=False),
        sa.Column("display_domain", sa.Text(), nullable=False),
        sa.Column("unicode_domain", sa.Text(), nullable=False),
        sa.Column("punycode_domain", sa.Text(), nullable=False),
        sa.Column(
            "is_legitimate",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["brand_id"],
            ["brands.id"],
            name="fk_candidates_brand_id_brands",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "brand_id",
            "canonical_domain",
            name="uq_candidates_brand_canonical_domain",
        ),
        sa.CheckConstraint(
            "canonical_domain = lower(canonical_domain)",
            name="ck_candidates_canonical_domain_lowercase",
        ),
        sa.CheckConstraint(
            "last_seen_at >= first_seen_at",
            name="ck_candidates_seen_order",
        ),
    )
    op.create_index(
        "ix_candidates_canonical_domain", "candidates", ["canonical_domain"]
    )
    op.create_index("ix_candidates_first_seen_at", "candidates", ["first_seen_at"])
    op.create_table(
        "discovery_events",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("candidate_id", sa.BigInteger(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("permutation_type", sa.Text()),
        sa.Column("discovered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "raw_record",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "is_synthetic",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["candidates.id"],
            name="fk_discovery_events_candidate_id_candidates",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "source = 'synthetic_fixture'",
            name="ck_discovery_events_synthetic_source",
        ),
        sa.CheckConstraint(
            "is_synthetic",
            name="ck_discovery_events_is_synthetic",
        ),
    )
    op.create_index("ix_discovery_events_source", "discovery_events", ["source"])
    op.create_index(
        "ix_discovery_events_discovered_at",
        "discovery_events",
        ["discovered_at"],
    )
    op.create_table(
        "processing_errors",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("raw_record", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("error_code", sa.String(length=64), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("processing_stage", sa.String(length=64), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "source = 'synthetic_fixture'",
            name="ck_processing_errors_synthetic_source",
        ),
    )
    op.create_index(
        "ix_processing_errors_occurred_at",
        "processing_errors",
        ["occurred_at"],
    )
    op.create_index(
        "ix_processing_errors_processing_stage",
        "processing_errors",
        ["processing_stage"],
    )


def downgrade() -> None:
    op.drop_table("processing_errors")
    op.drop_index("ix_discovery_events_discovered_at", table_name="discovery_events")
    op.drop_index("ix_discovery_events_source", table_name="discovery_events")
    op.drop_table("discovery_events")
    op.drop_index("ix_candidates_first_seen_at", table_name="candidates")
    op.drop_index("ix_candidates_canonical_domain", table_name="candidates")
    op.drop_table("candidates")
    op.drop_table("brands")
