"""Schema silver (ADR 0002, ticket T1.2) : silver.cash_flow, silver.cash_position,
silver.instrument, silver.quarantine.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS silver")

    op.create_table(
        "cash_flow",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("flow_id", sa.String(100), nullable=False, unique=True),
        sa.Column("flow_date", sa.Date, nullable=False),
        sa.Column("direction", sa.String(10), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("certainty", sa.String(20), nullable=False),
        sa.Column("source_dataset", sa.String(100), nullable=False),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("batch_id", sa.String(36), nullable=False),
        sa.Column("bronze_deposited_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        schema="silver",
    )

    op.create_table(
        "cash_position",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("position_id", sa.String(100), nullable=False, unique=True),
        sa.Column("as_of_date", sa.Date, nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("available_liquidity", sa.Numeric(18, 2), nullable=False),
        sa.Column("mobilizable_liquidity", sa.Numeric(18, 2), nullable=False),
        sa.Column("source_dataset", sa.String(100), nullable=False),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("batch_id", sa.String(36), nullable=False),
        sa.Column("bronze_deposited_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        schema="silver",
    )

    op.create_table(
        "instrument",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("instrument_id", sa.String(100), nullable=False, unique=True),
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
        sa.Column("batch_id", sa.String(36), nullable=False),
        sa.Column("bronze_deposited_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        schema="silver",
    )

    op.create_table(
        "quarantine",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("dataset", sa.String(100), nullable=False),
        sa.Column("batch_id", sa.String(36), nullable=False),
        sa.Column("row_ref", sa.String(200), nullable=False),
        sa.Column("rule_violated", sa.String(200), nullable=False),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("quarantined_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        schema="silver",
    )
    op.create_index(
        "idx_quarantine_dataset_batch", "quarantine", ["dataset", "batch_id"], schema="silver"
    )


def downgrade() -> None:
    op.drop_table("quarantine", schema="silver")
    op.drop_table("instrument", schema="silver")
    op.drop_table("cash_position", schema="silver")
    op.drop_table("cash_flow", schema="silver")
    op.execute("DROP SCHEMA IF EXISTS silver")
