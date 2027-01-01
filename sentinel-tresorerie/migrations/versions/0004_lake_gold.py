"""Schema gold (ADR 0002, ticket T1.3) : gold.cash_position, gold.cash_flow, gold.instrument.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS gold")

    op.create_table(
        "cash_position",
        sa.Column("position_id", sa.String(100), primary_key=True),
        sa.Column("as_of_date", sa.Date, nullable=False, unique=True),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("available_liquidity", sa.Numeric(18, 2), nullable=False),
        sa.Column("mobilizable_liquidity", sa.Numeric(18, 2), nullable=False),
        sa.Column("source_dataset", sa.String(100), nullable=False, unique=True),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("silver_batch_id", sa.String(36), nullable=False),
        sa.Column("publish_batch_id", sa.String(36), nullable=False),
        schema="gold",
    )

    op.create_table(
        "cash_flow",
        sa.Column("flow_id", sa.String(100), primary_key=True),
        sa.Column("flow_date", sa.Date, nullable=False),
        sa.Column("direction", sa.String(10), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("certainty", sa.String(20), nullable=False),
        sa.Column("source_dataset", sa.String(100), nullable=False),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("silver_batch_id", sa.String(36), nullable=False),
        sa.Column("publish_batch_id", sa.String(36), nullable=False),
        schema="gold",
    )
    op.create_index(
        "idx_gold_cash_flow_source_date",
        "cash_flow",
        ["source_dataset", "flow_date"],
        schema="gold",
    )

    op.create_table(
        "instrument",
        sa.Column("instrument_id", sa.String(100), primary_key=True),
        sa.Column("instrument_type", sa.String(10), nullable=False),
        sa.Column("issuer_country", sa.String(50), nullable=False),
        sa.Column("nominal_unit", sa.Numeric(18, 2), nullable=False),
        sa.Column("tenor_days", sa.Integer, nullable=False),
        sa.Column("rate_pct", sa.Numeric(9, 4), nullable=False),
        sa.Column("price_pct", sa.Numeric(9, 4), nullable=True),
        sa.Column("issue_date", sa.Date, nullable=False),
        sa.Column("maturity_date", sa.Date, nullable=False),
        sa.Column("day_count_convention", sa.String(20), nullable=False),
        sa.Column("fee_bps", sa.Numeric(9, 4), nullable=False),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("silver_batch_id", sa.String(36), nullable=False),
        sa.Column("publish_batch_id", sa.String(36), nullable=False),
        schema="gold",
    )


def downgrade() -> None:
    op.drop_table("instrument", schema="gold")
    op.drop_table("cash_flow", schema="gold")
    op.drop_table("cash_position", schema="gold")
    op.execute("DROP SCHEMA IF EXISTS gold")
