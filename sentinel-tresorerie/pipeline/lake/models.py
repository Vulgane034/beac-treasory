"""Modèles ORM du schéma `lake` (registre bronze + lignage), ADR 0002 / §1 de
docs/data-governance.md.

Déclarés dans une Base dédiée (`LakeBase`), distincte de
`pipeline.chargement.models.Base` (schéma MSVT historique) — deux domaines
indépendants dans la même base PostgreSQL.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class LakeBase(DeclarativeBase):
    pass


class Layer(enum.StrEnum):
    bronze = "bronze"
    silver = "silver"
    gold = "gold"


class LineageOperation(enum.StrEnum):
    ingest = "ingest"
    validate = "validate"
    transform = "transform"
    publish = "publish"


class LineageStatus(enum.StrEnum):
    success = "success"
    failed = "failed"
    partial = "partial"


class BronzeRegistryEntry(LakeBase):
    """Une ligne par fichier déposé en bronze (immuable, jamais réécrite)."""

    __tablename__ = "bronze_registry"
    __table_args__ = (
        # Composite, pas global : deux datasets différents peuvent légitimement
        # déposer un fichier au contenu identique (cf. revue T1.1, motif 3).
        UniqueConstraint("dataset", "checksum", name="uq_bronze_registry_dataset_checksum"),
        {"schema": "lake"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset: Mapped[str] = mapped_column(String(100), nullable=False)
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    file_path: Mapped[str] = mapped_column(String, nullable=False)
    original_name: Mapped[str] = mapped_column(String, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    deposited_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class LineageEvent(LakeBase):
    """Un événement par opération de couche (ingest/validate/transform/publish)."""

    __tablename__ = "lineage_event"
    __table_args__ = {"schema": "lake"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True)
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    dataset: Mapped[str] = mapped_column(String(100), nullable=False)
    layer: Mapped[Layer] = mapped_column(Enum(Layer, name="layer"), nullable=False)
    operation: Mapped[LineageOperation] = mapped_column(
        Enum(LineageOperation, name="lineage_operation"), nullable=False
    )
    upstream_ref: Mapped[str | None] = mapped_column(String, nullable=True)
    row_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actor: Mapped[str] = mapped_column(String(100), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[LineageStatus] = mapped_column(
        Enum(LineageStatus, name="lineage_status"), nullable=False
    )
