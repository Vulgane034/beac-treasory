"""Vision groupe (ADR 0004, ticket T8) : entités, et rattachement des positions.

Une position déjà présente reçoit l'entité `NON_RATTACHEE`, inconnue du référentiel : la
publication gold est refusée tant que le lot n'a pas été rejoué avec un `entity_id`.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "entity",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("entity_id", sa.String(50), nullable=False, unique=True),
        sa.Column("entity_name", sa.String(100), nullable=False),
        sa.Column("country", sa.String(50), nullable=False),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("batch_id", sa.String(36), nullable=False),
        sa.Column("bronze_deposited_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        schema="silver",
    )
    op.create_table(
        "entity",
        sa.Column("entity_id", sa.String(50), primary_key=True),
        sa.Column("entity_name", sa.String(100), nullable=False),
        sa.Column("country", sa.String(50), nullable=False),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("silver_batch_id", sa.String(36), nullable=False),
        sa.Column("publish_batch_id", sa.String(36), nullable=False),
        schema="gold",
    )
    for schema in ("silver", "gold"):
        op.add_column(
            "cash_position",
            sa.Column("entity_id", sa.String(50), nullable=False, server_default="NON_RATTACHEE"),
            schema=schema,
        )
        op.alter_column("cash_position", "entity_id", server_default=None, schema=schema)
    op.drop_constraint("cash_position_as_of_date_key", "cash_position", schema="gold")
    op.create_unique_constraint(
        "uq_gold_cash_position_date_entity",
        "cash_position",
        ["as_of_date", "entity_id"],
        schema="gold",
    )


def downgrade() -> None:
    """Gold est vidé : plusieurs entités à une même date violeraient l'ancienne unicité.
    Il se reconstruit depuis silver."""
    op.execute("DELETE FROM gold.cash_position")
    op.execute("DELETE FROM gold.cash_flow")
    op.drop_constraint("uq_gold_cash_position_date_entity", "cash_position", schema="gold")
    op.create_unique_constraint(
        "cash_position_as_of_date_key", "cash_position", ["as_of_date"], schema="gold"
    )
    for schema in ("silver", "gold"):
        op.drop_column("cash_position", "entity_id", schema=schema)
        op.drop_table("entity", schema=schema)
