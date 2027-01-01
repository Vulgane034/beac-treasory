"""Migrations et pipeline bronze -> silver contre un PostgreSQL réel.

SQLite ne reproduit ni les types ENUM ni les schémas : ces tests couvrent ce que
`lake_session` ne peut pas voir. Ils exigent `SENTINEL_TEST_DATABASE_URL` et sont
ignorés sinon. La base visée est VIDÉE : son nom doit finir par `_test`.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.data_hub import (
    compute_cash_position_ladder,
    load_cash_flows,
    load_cash_position,
    load_instrument_catalog,
)
from backend.app.main import create_app
from pipeline.lake.bronze_ingest import ingest_batch
from pipeline.lake.gold_models import CashFlowGold
from pipeline.lake.models import LakeBase, LineageEvent, LineageStatus
from pipeline.lake.run_batch import run_batch
from pipeline.lake.silver_conform import conform_dataset
from pipeline.lake.silver_models import CashPositionSilver, SilverQuarantineEntry

ROOT = Path(__file__).resolve().parents[2]
URL = os.environ.get("SENTINEL_TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(URL is None, reason="SENTINEL_TEST_DATABASE_URL non défini")


def _alembic(*args: str) -> None:
    assert URL is not None
    done = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=ROOT,
        env={**os.environ, "DATABASE_URL": URL},
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr[-2000:]


@pytest.fixture
def pg_engine() -> Iterator[Engine]:
    assert URL is not None
    if not (make_url(URL).database or "").endswith("_test"):
        pytest.fail("SENTINEL_TEST_DATABASE_URL doit viser une base dont le nom finit par _test")
    engine = create_engine(URL)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA IF EXISTS lake, silver, gold, public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    yield engine
    engine.dispose()


def _enum_names(engine: Engine) -> set[str]:
    with engine.connect() as connection:
        return set(connection.scalars(text("SELECT typname FROM pg_type WHERE typtype = 'e'")))


def test_migrations_upgrade_downgrade_and_upgrade_again(pg_engine: Engine) -> None:
    _alembic("upgrade", "head")
    assert {"lineage_operation", "statut_donnee"} <= _enum_names(pg_engine)

    _alembic("downgrade", "base")
    assert inspect(pg_engine).get_table_names() == ["alembic_version"]
    assert _enum_names(pg_engine) == set()

    _alembic("upgrade", "head")


def test_lake_models_match_migrated_columns(pg_engine: Engine) -> None:
    _alembic("upgrade", "head")
    inspector = inspect(pg_engine)
    for table in LakeBase.metadata.tables.values():
        migrated = {
            c["name"]: c["nullable"] for c in inspector.get_columns(table.name, table.schema)
        }
        assert set(migrated) == set(table.columns.keys()), table.fullname


def test_bronze_to_silver_on_postgres(pg_engine: Engine, tmp_path: Path) -> None:
    _alembic("upgrade", "head")
    source = tmp_path / "position.csv"
    source.write_text(
        "position_id,entity_id,as_of_date,currency,available_liquidity,mobilizable_liquidity,"
        "source_dataset,is_synthetic\n"
        "p1,BQ-A,2026-12-01,XAF,10000000000.25,6000000000,gen_v1,true\n"
        "p2,BQ-A,2026-12-01,XAF,5,8,gen_v1,true\n",
        encoding="utf-8",
    )
    with Session(pg_engine) as session:
        for _ in range(2):  # le second passage doit être idempotent
            batch = ingest_batch(
                "treasury_cash_position", source, session=session, lake_root=tmp_path / "bronze"
            )
            result = conform_dataset("treasury_cash_position", batch.batch_id, session=session)
            assert result.status == LineageStatus.partial

        row = session.query(CashPositionSilver).one()
        assert row.available_liquidity == Decimal("10000000000.25")
        assert {q.row_ref for q in session.query(SilverQuarantineEntry)} == {"p2"}
        assert session.query(LineageEvent).count() == 4


def test_synthetic_dataset_reaches_the_data_hub_on_postgres(
    pg_engine: Engine, tmp_path: Path
) -> None:
    """Parcours complet du jeu versionné, rejoué deux fois (idempotence)."""
    _alembic("upgrade", "head")
    as_of = date(2027, 1, 4)
    with Session(pg_engine) as session:
        for _ in range(2):
            run_batch(ROOT / "data" / "synthetic", session=session, lake_root=tmp_path / "bronze")

        assert session.query(CashFlowGold).count() == 204
        assert len(load_instrument_catalog(session)) == 3
        ladder = compute_cash_position_ladder(
            load_cash_position(session, as_of, "BQ-A"),
            load_cash_flows(session, as_of, 30, "BQ-A"),
            30,
        )
    assert ladder.days[-1].closing_liquidity == Decimal("3500000000")
    assert ladder.lowest_day.horizon_day == 25
    assert ladder.lowest_day.closing_liquidity == Decimal("2900000000")


def test_simulation_api_reads_postgres(pg_engine: Engine, tmp_path: Path) -> None:
    """L'API ouvre elle-même sa session : 503 sans tables, puis simulation et fiche."""
    assert URL is not None
    settings = Settings(database_url=URL)
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    client = TestClient(app, headers={"X-Sentinel-Role": "analyst"})
    client.params = {"entity_id": "BQ-A"}  # type: ignore[assignment]
    scenario = {
        "scenario_id": "PG",
        "as_of_date": "2027-01-04",
        "available_liquidity": "10000000000",
        "forecast_horizon_days": 30,
        "constraints_version": "v0.1-demo",
    }
    assert client.post("/api/v1/scenarios/simulate", json=scenario).status_code == 503

    _alembic("upgrade", "head")
    with Session(pg_engine) as session:
        run_batch(ROOT / "data" / "synthetic", session=session, lake_root=tmp_path / "bronze")
    response = client.post("/api/v1/scenarios/simulate", json=scenario)
    assert response.status_code == 200, response.text
    last = response.json()["liquidity_by_horizon"][-1]
    assert Decimal(last["post_investment_liquidity"]) == Decimal("3500000000")
    assert client.get("/api/v1/decisions/PG/brief").status_code == 200


def test_existing_positions_survive_the_multi_entity_migration(
    pg_engine: Engine, tmp_path: Path
) -> None:
    """0005 sur une base déjà remplie : la position reste, non rattachée, jusqu'au prochain lot."""
    _alembic("upgrade", "0004")
    with pg_engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO silver.cash_position (position_id, as_of_date, currency,"
                " available_liquidity, mobilizable_liquidity, source_dataset, is_synthetic,"
                " batch_id, bronze_deposited_at) VALUES ('POS-20270104', '2027-01-04', 'XAF',"
                " 1, 1, 'synthetic_treasury_v1_20270104', true, 'ancien', '2026-12-01')"
            )
        )
    _alembic("upgrade", "head")
    with Session(pg_engine) as session:
        assert session.query(CashPositionSilver).one().entity_id == "NON_RATTACHEE"
        run_batch(ROOT / "data" / "synthetic", session=session, lake_root=tmp_path / "bronze")
        entities = {row.entity_id for row in session.query(CashPositionSilver)}
    assert entities == {"BQ-A", "BQ-B", "BQ-C", "BQ-D"}
    _alembic("downgrade", "0004")
    _alembic("upgrade", "head")
