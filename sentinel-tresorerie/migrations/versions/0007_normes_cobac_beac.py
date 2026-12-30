"""Normes COBAC et BEAC (ADR 0006, ticket T10).

Les plafonds de groupe inventés disparaissent : la limite se calcule sur les fonds propres.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

AMOUNTS = (
    "net_own_funds",
    "risk_weighted_assets",
    "sight_deposits",
    "savings_deposits",
    "term_deposits",
    "term_deposits_under_1m",
    "central_bank_drawing_rights",
    "customer_loans_due_under_1m",
    "customer_debit_accounts",
    "off_balance_commitments",
    "long_term_resources",
    "long_term_uses",
    "reserve_average_balance",
)


def upgrade() -> None:
    for schema in ("silver", "gold"):
        op.drop_column("counterparty", "group_limit", schema=schema)
        op.add_column(
            "exposure",
            sa.Column("guarantee", sa.String(20), nullable=False, server_default="none"),
            schema=schema,
        )
        op.alter_column("exposure", "guarantee", server_default=None, schema=schema)
    op.create_table(
        "regulatory_balance",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("balance_id", sa.String(50), nullable=False, unique=True),
        sa.Column("entity_id", sa.String(50), nullable=False),
        sa.Column("as_of_date", sa.Date, nullable=False),
        *(sa.Column(name, sa.Numeric(18, 2), nullable=False) for name in AMOUNTS),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("batch_id", sa.String(36), nullable=False),
        sa.Column("bronze_deposited_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        schema="silver",
    )
    op.create_table(
        "regulatory_balance",
        sa.Column("balance_id", sa.String(50), primary_key=True),
        sa.Column("entity_id", sa.String(50), nullable=False),
        sa.Column("as_of_date", sa.Date, nullable=False),
        *(sa.Column(name, sa.Numeric(18, 2), nullable=False) for name in AMOUNTS),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("silver_batch_id", sa.String(36), nullable=False),
        sa.Column("publish_batch_id", sa.String(36), nullable=False),
        sa.UniqueConstraint("entity_id", "as_of_date", name="uq_gold_regulatory_balance"),
        schema="gold",
    )


def downgrade() -> None:
    for schema in ("gold", "silver"):
        op.drop_table("regulatory_balance", schema=schema)
        op.drop_column("exposure", "guarantee", schema=schema)
        op.add_column("counterparty", sa.Column("group_limit", sa.Numeric(18, 2)), schema=schema)
