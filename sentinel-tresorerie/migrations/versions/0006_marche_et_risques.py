"""Marché et risques (ADR 0005, ticket T9) : contreparties, engagements, données de marché.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

TABLES = ("counterparty", "exposure", "market_observation", "market_auction")


def upgrade() -> None:
    op.create_table(
        "counterparty",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("counterparty_id", sa.String(50), nullable=False, unique=True),
        sa.Column("counterparty_name", sa.String(100), nullable=False),
        sa.Column("counterparty_type", sa.String(20), nullable=False),
        sa.Column("country", sa.String(50), nullable=False),
        sa.Column("group_limit", sa.Numeric(18, 2), nullable=True),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("batch_id", sa.String(36), nullable=False),
        sa.Column("bronze_deposited_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        schema="silver",
    )
    op.create_table(
        "counterparty",
        sa.Column("counterparty_id", sa.String(50), primary_key=True),
        sa.Column("counterparty_name", sa.String(100), nullable=False),
        sa.Column("counterparty_type", sa.String(20), nullable=False),
        sa.Column("country", sa.String(50), nullable=False),
        sa.Column("group_limit", sa.Numeric(18, 2), nullable=True),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("silver_batch_id", sa.String(36), nullable=False),
        sa.Column("publish_batch_id", sa.String(36), nullable=False),
        schema="gold",
    )
    op.create_table(
        "exposure",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("exposure_id", sa.String(100), nullable=False, unique=True),
        sa.Column("entity_id", sa.String(50), nullable=False),
        sa.Column("counterparty_id", sa.String(50), nullable=False),
        sa.Column("as_of_date", sa.Date, nullable=False),
        sa.Column("product", sa.String(30), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("days_past_due", sa.Integer, nullable=False),
        sa.Column("provision_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("batch_id", sa.String(36), nullable=False),
        sa.Column("bronze_deposited_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        schema="silver",
    )
    op.create_table(
        "exposure",
        sa.Column("exposure_id", sa.String(100), primary_key=True),
        sa.Column("entity_id", sa.String(50), nullable=False),
        sa.Column("counterparty_id", sa.String(50), nullable=False),
        sa.Column("as_of_date", sa.Date, nullable=False),
        sa.Column("product", sa.String(30), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("days_past_due", sa.Integer, nullable=False),
        sa.Column("provision_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("silver_batch_id", sa.String(36), nullable=False),
        sa.Column("publish_batch_id", sa.String(36), nullable=False),
        schema="gold",
    )
    op.create_table(
        "market_observation",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("observation_id", sa.String(100), nullable=False, unique=True),
        sa.Column("series", sa.String(30), nullable=False),
        sa.Column("country", sa.String(50), nullable=False),
        sa.Column("item", sa.String(50), nullable=False),
        sa.Column("rank", sa.Integer, nullable=False),
        sa.Column("tenor_days", sa.Integer, nullable=True),
        sa.Column("period_end", sa.Date, nullable=False),
        sa.Column("value", sa.Numeric(18, 4), nullable=False),
        sa.Column("unit", sa.String(10), nullable=False),
        sa.Column("source_name", sa.String(200), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=False),
        sa.Column("retrieved_on", sa.Date, nullable=False),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("batch_id", sa.String(36), nullable=False),
        sa.Column("bronze_deposited_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        schema="silver",
    )
    op.create_table(
        "market_observation",
        sa.Column("observation_id", sa.String(100), primary_key=True),
        sa.Column("series", sa.String(30), nullable=False),
        sa.Column("country", sa.String(50), nullable=False),
        sa.Column("item", sa.String(50), nullable=False),
        sa.Column("rank", sa.Integer, nullable=False),
        sa.Column("tenor_days", sa.Integer, nullable=True),
        sa.Column("period_end", sa.Date, nullable=False),
        sa.Column("value", sa.Numeric(18, 4), nullable=False),
        sa.Column("unit", sa.String(10), nullable=False),
        sa.Column("source_name", sa.String(200), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=False),
        sa.Column("retrieved_on", sa.Date, nullable=False),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("silver_batch_id", sa.String(36), nullable=False),
        sa.Column("publish_batch_id", sa.String(36), nullable=False),
        schema="gold",
    )
    op.create_table(
        "market_auction",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("auction_id", sa.String(100), nullable=False, unique=True),
        sa.Column("country", sa.String(50), nullable=False),
        sa.Column("auction_date", sa.Date, nullable=False),
        sa.Column("instrument_type", sa.String(10), nullable=False),
        sa.Column("tenor_label", sa.String(50), nullable=False),
        sa.Column("amount_sought", sa.Numeric(18, 2), nullable=False),
        sa.Column("amount_bid", sa.Numeric(18, 2), nullable=True),
        sa.Column("amount_awarded", sa.Numeric(18, 2), nullable=True),
        sa.Column("avg_rate_pct", sa.Numeric(9, 4), nullable=True),
        sa.Column("avg_yield_pct", sa.Numeric(9, 4), nullable=True),
        sa.Column("source_name", sa.String(200), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=False),
        sa.Column("retrieved_on", sa.Date, nullable=False),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("batch_id", sa.String(36), nullable=False),
        sa.Column("bronze_deposited_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        schema="silver",
    )
    op.create_table(
        "market_auction",
        sa.Column("auction_id", sa.String(100), primary_key=True),
        sa.Column("country", sa.String(50), nullable=False),
        sa.Column("auction_date", sa.Date, nullable=False),
        sa.Column("instrument_type", sa.String(10), nullable=False),
        sa.Column("tenor_label", sa.String(50), nullable=False),
        sa.Column("amount_sought", sa.Numeric(18, 2), nullable=False),
        sa.Column("amount_bid", sa.Numeric(18, 2), nullable=True),
        sa.Column("amount_awarded", sa.Numeric(18, 2), nullable=True),
        sa.Column("avg_rate_pct", sa.Numeric(9, 4), nullable=True),
        sa.Column("avg_yield_pct", sa.Numeric(9, 4), nullable=True),
        sa.Column("source_name", sa.String(200), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=False),
        sa.Column("retrieved_on", sa.Date, nullable=False),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("silver_batch_id", sa.String(36), nullable=False),
        sa.Column("publish_batch_id", sa.String(36), nullable=False),
        schema="gold",
    )


def downgrade() -> None:
    for table in reversed(TABLES):
        for schema in ("gold", "silver"):
            op.drop_table(table, schema=schema)
