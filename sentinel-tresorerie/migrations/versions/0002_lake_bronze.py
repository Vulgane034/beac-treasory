"""Schema lake (ADR 0002) : lake.bronze_registry, lake.lineage_event.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ENUM

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

# create_type=False : les types sont créés explicitement dans upgrade() ; sans cela,
# op.create_table les recrée et PostgreSQL échoue (DuplicateObject).
layer = ENUM("bronze", "silver", "gold", name="layer", create_type=False)
lineage_operation = ENUM(
    "ingest", "validate", "transform", "publish", name="lineage_operation", create_type=False
)
lineage_status = ENUM("success", "failed", "partial", name="lineage_status", create_type=False)


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS lake")

    bind = op.get_bind()
    for enum_type in (layer, lineage_operation, lineage_status):
        enum_type.create(bind, checkfirst=True)

    op.create_table(
        "bronze_registry",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("dataset", sa.String(100), nullable=False),
        sa.Column("batch_id", sa.String(36), nullable=False),
        sa.Column("file_path", sa.Text, nullable=False),
        sa.Column("original_name", sa.Text, nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("size_bytes", sa.Integer, nullable=False),
        sa.Column("deposited_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("dataset", "checksum", name="uq_bronze_registry_dataset_checksum"),
        schema="lake",
    )
    op.create_index(
        "idx_bronze_registry_dataset_batch",
        "bronze_registry",
        ["dataset", "batch_id"],
        schema="lake",
    )

    op.create_table(
        "lineage_event",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("event_id", sa.String(36), nullable=False, unique=True),
        sa.Column("batch_id", sa.String(36), nullable=False),
        sa.Column("dataset", sa.String(100), nullable=False),
        sa.Column("layer", layer, nullable=False),
        sa.Column("operation", lineage_operation, nullable=False),
        sa.Column("upstream_ref", sa.Text),
        sa.Column("row_count", sa.Integer),
        sa.Column("checksum", sa.String(64)),
        sa.Column("actor", sa.String(100), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("status", lineage_status, nullable=False),
        schema="lake",
    )
    op.create_index(
        "idx_lineage_event_dataset_batch",
        "lineage_event",
        ["dataset", "batch_id"],
        schema="lake",
    )


def downgrade() -> None:
    op.drop_table("lineage_event", schema="lake")
    op.drop_table("bronze_registry", schema="lake")

    bind = op.get_bind()
    for enum_type in (lineage_status, lineage_operation, layer):
        enum_type.drop(bind, checkfirst=True)

    op.execute("DROP SCHEMA IF EXISTS lake")
