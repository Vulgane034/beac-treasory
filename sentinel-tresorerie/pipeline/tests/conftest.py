"""Fixtures communes aux tests du datalake (pipeline/lake)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from pipeline.lake.gold_models import (  # noqa: F401 — enregistre les tables gold.*
    CashFlowGold,
    CashPositionGold,
    InstrumentGold,
)
from pipeline.lake.models import LakeBase
from pipeline.lake.silver_models import (  # noqa: F401 — enregistre les tables silver.*
    CashFlowSilver,
    CashPositionSilver,
    InstrumentSilver,
    SilverQuarantineEntry,
)


@pytest.fixture
def lake_session() -> Iterator[Session]:
    """Session SQLAlchemy sur SQLite en mémoire ; chaque schéma PostgreSQL y est une
    base attachée, car silver et gold ont des tables de même nom.

    Ne remplace pas PostgreSQL : voir test_postgres_integration.py.
    """
    # Une seule connexion, partagée avec le fil d'exécution des endpoints de l'API.
    engine = create_engine(
        "sqlite:///:memory:", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def _attach_schemas(connection: sqlite3.Connection, _record: object) -> None:
        for schema in ("lake", "silver", "gold"):
            connection.execute(f"ATTACH DATABASE ':memory:' AS {schema}")

    LakeBase.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def lake_root(tmp_path: Path) -> Path:
    """Racine bronze isolée par test — ne jamais écrire dans data/lake/ réel
    (cf. revue T1.1, motif 5)."""
    return tmp_path / "lake" / "bronze"
