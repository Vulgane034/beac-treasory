"""Tests du ticket T1.3 : jeu synthétique, publication gold et lecture par data_hub."""

from collections.abc import Iterable
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from backend.app.data_hub import (
    AmbiguousEntityError,
    CashFlow,
    CashPosition,
    CashPositionNotFoundError,
    compute_cash_position_ladder,
    load_cash_flows,
    load_cash_position,
    load_entities,
    load_instrument_catalog,
    repository,
)
from pipeline.lake.gold_build import GoldConsistencyError, publish_gold
from pipeline.lake.gold_models import CashFlowGold, CashPositionGold
from pipeline.lake.models import (
    BronzeRegistryEntry,
    LakeBase,
    Layer,
    LineageEvent,
    LineageOperation,
    LineageStatus,
)
from pipeline.lake.run_batch import BatchRejectedError, run_batch
from pipeline.lake.silver_models import CashFlowSilver, CashPositionSilver
from scripts.generate_synthetic_data import (
    DEFAULT_AS_OF,
    DEFAULT_SEED,
    OUTPUT_DIR,
    build_datasets,
    write_datasets,
)

BILLION = Decimal(1_000_000_000)


def _run(session: Session, lake_root: Path, as_of: date = DEFAULT_AS_OF) -> str:
    source = lake_root.parent / f"source-{as_of}"
    write_datasets(build_datasets(as_of, DEFAULT_SEED), source)
    return run_batch(source, session=session, lake_root=lake_root).batch_id


def _position(available: str = "100") -> CashPosition:
    return CashPosition(
        position_id="p",
        entity_id="BQ-A",
        as_of_date=DEFAULT_AS_OF,
        currency="XAF",
        available_liquidity=Decimal(available),
        mobilizable_liquidity=Decimal(available),
        source_dataset="s",
        is_synthetic=True,
    )


def _flow(day: int, signed_amount: str) -> CashFlow:
    amount = Decimal(signed_amount)
    return CashFlow(
        flow_id=f"f{day}{signed_amount}",
        flow_date=DEFAULT_AS_OF + timedelta(days=day),
        direction="inflow" if amount > 0 else "outflow",
        amount=abs(amount),
        currency="XAF",
        category="test",
        certainty="contractual",
        source_dataset="s",
        is_synthetic=True,
    )


# --- Jeu synthétique


def test_versioned_files_are_reproducible(tmp_path: Path) -> None:
    for path in write_datasets(build_datasets(DEFAULT_AS_OF, DEFAULT_SEED), tmp_path):
        assert path.read_text("utf-8") == (OUTPUT_DIR / path.name).read_text("utf-8")


@pytest.mark.parametrize("seed", range(25))
@pytest.mark.parametrize(
    ("bank", "net", "low_day", "low"),
    [
        (0, "-6.5", 25, "2.9"),
        (1, "-3", 18, "21.5"),
        (2, "-5.2", 17, "-0.8"),
        (3, "-2.2", 22, "0.55"),
    ],
)
def test_profile_is_the_same_whatever_the_seed(
    seed: int, bank: int, net: str, low_day: int, low: str
) -> None:
    datasets = build_datasets(DEFAULT_AS_OF, seed)
    position = CashPosition.model_validate(datasets["treasury_cash_position"][bank])
    flows = [CashFlow.model_validate(row) for row in datasets["treasury_cash_flow"]]
    flows = [flow for flow in flows if flow.source_dataset == position.source_dataset]

    ladder = compute_cash_position_ladder(position, flows, 30)

    assert all(f.amount > 0 for f in flows)
    assert ladder.net_flow == Decimal(net) * BILLION
    assert ladder.lowest_day.horizon_day == low_day
    assert ladder.lowest_day.closing_liquidity == Decimal(low) * BILLION


def test_generator_refuses_a_date_that_breaks_its_calendar() -> None:
    with pytest.raises(ValueError, match="lundi"):
        build_datasets(date(2027, 1, 5), DEFAULT_SEED)


# --- Publication gold


def test_gold_totals_match_silver(lake_session: Session, lake_root: Path) -> None:
    _run(lake_session, lake_root)

    def totals(rows: Iterable[CashFlowSilver | CashFlowGold]) -> dict[str, Decimal]:
        result = {"inflow": Decimal(0), "outflow": Decimal(0)}
        for row in rows:
            result[row.direction] += row.amount
        return result

    assert totals(lake_session.query(CashFlowGold)) == totals(lake_session.query(CashFlowSilver))


def test_rerun_replaces_gold_without_duplicates(lake_session: Session, lake_root: Path) -> None:
    first = _run(lake_session, lake_root)
    second = _run(lake_session, lake_root)

    assert first != second
    assert lake_session.query(CashFlowGold).count() == 204
    assert {row.publish_batch_id for row in lake_session.query(CashFlowGold)} == {second}


def test_gold_row_can_be_traced_back_to_its_bronze_file(
    lake_session: Session, lake_root: Path
) -> None:
    _run(lake_session, lake_root)
    _run(lake_session, lake_root)  # la remontée doit survivre à une réimportation
    row = lake_session.query(CashFlowGold).first()
    assert row is not None

    def event(layer: Layer, operation: LineageOperation, batch_id: str) -> LineageEvent:
        return (
            lake_session.query(LineageEvent)
            .filter_by(
                dataset="treasury_cash_flow", layer=layer, operation=operation, batch_id=batch_id
            )
            .one()
        )

    event(Layer.gold, LineageOperation.publish, row.publish_batch_id)
    event(Layer.silver, LineageOperation.validate, row.silver_batch_id)
    ingest = event(Layer.bronze, LineageOperation.ingest, row.silver_batch_id)
    bronze = (
        lake_session.query(BronzeRegistryEntry)
        .filter_by(dataset="treasury_cash_flow", checksum=ingest.checksum)
        .one()
    )
    assert row.flow_id in Path(bronze.file_path).read_text("utf-8")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"source_dataset": "inconnu"}, "sans position associée"),
        ({"flow_date": DEFAULT_AS_OF - timedelta(days=1)}, "antérieurs à l'arrêté"),
    ],
)
def test_inconsistent_silver_leaves_gold_untouched(
    lake_session: Session, lake_root: Path, change: dict[str, object], message: str
) -> None:
    published = _run(lake_session, lake_root)
    lake_session.query(CashFlowSilver).filter_by(flow_id="FLX-20270104-001").update(change)  # type: ignore[arg-type]
    lake_session.commit()

    with pytest.raises(GoldConsistencyError, match=message):
        publish_gold("rejete", session=lake_session)

    assert {row.publish_batch_id for row in lake_session.query(CashFlowGold)} == {published}
    events = lake_session.query(LineageEvent).filter_by(batch_id="rejete")
    assert {e.status for e in events} == {LineageStatus.failed}


def test_two_positions_for_the_same_date_are_refused(
    lake_session: Session, lake_root: Path
) -> None:
    _run(lake_session, lake_root)
    original = lake_session.query(CashPositionSilver).filter_by(entity_id="BQ-A").one()
    columns = {c: getattr(original, c) for c in CashPositionSilver.__table__.columns.keys()}
    del columns["id"]
    columns |= {"position_id": "autre", "source_dataset": "autre"}
    lake_session.add(CashPositionSilver(**columns))
    lake_session.commit()

    with pytest.raises(GoldConsistencyError, match="plusieurs positions"):
        publish_gold("rejete", session=lake_session)


def test_a_position_of_an_unknown_entity_is_refused(lake_session: Session, lake_root: Path) -> None:
    _run(lake_session, lake_root)
    lake_session.query(CashPositionSilver).filter_by(entity_id="BQ-C").update({"entity_id": "?"})
    lake_session.commit()

    with pytest.raises(GoldConsistencyError, match="entités inconnues"):
        publish_gold("rejete", session=lake_session)


def test_publishing_without_position_is_refused(lake_session: Session) -> None:
    with pytest.raises(GoldConsistencyError, match="aucune position"):
        publish_gold("vide", session=lake_session)


def test_a_silver_reject_blocks_publication(lake_session: Session, lake_root: Path) -> None:
    datasets = build_datasets(DEFAULT_AS_OF, DEFAULT_SEED)
    datasets["treasury_cash_flow"][3]["amount"] = ""
    source = lake_root.parent / "source"
    write_datasets(datasets, source)

    with pytest.raises(BatchRejectedError, match="treasury_cash_flow"):
        run_batch(source, session=lake_session, lake_root=lake_root)

    assert lake_session.query(CashPositionGold).count() == 0


def test_a_missing_file_stops_the_batch(
    lake_session: Session, lake_root: Path, tmp_path: Path
) -> None:
    with pytest.raises(BatchRejectedError, match="absents"):
        run_batch(tmp_path, session=lake_session, lake_root=lake_root)


# --- Lecture par data_hub


def test_data_hub_only_reads_columns_published_in_gold() -> None:
    for table in repository.metadata.tables.values():
        published = LakeBase.metadata.tables[table.fullname]
        assert set(table.columns.keys()) <= set(published.columns.keys())


def test_overlapping_cutoffs_are_never_mixed(lake_session: Session, lake_root: Path) -> None:
    """Deux arrêtés à une semaine d'écart partagent 23 jours : sans filtrage par jeu
    de données, leurs flux seraient additionnés."""
    next_week = DEFAULT_AS_OF + timedelta(days=7)
    _run(lake_session, lake_root)
    _run(lake_session, lake_root, next_week)
    assert lake_session.query(CashPositionGold).count() == 8

    for as_of in (DEFAULT_AS_OF, next_week):
        position = load_cash_position(lake_session, as_of, "BQ-A")
        flows = load_cash_flows(lake_session, as_of, 30, "BQ-A")
        ladder = compute_cash_position_ladder(position, flows, 30)
        assert ladder.days[-1].closing_liquidity == Decimal("3.5") * BILLION


def test_flows_respect_the_requested_horizon(lake_session: Session, lake_root: Path) -> None:
    _run(lake_session, lake_root)
    flows = load_cash_flows(lake_session, DEFAULT_AS_OF, 7, "BQ-A")
    assert max(f.flow_date for f in flows) == DEFAULT_AS_OF + timedelta(days=7)


def test_everything_exposed_is_labelled_synthetic(lake_session: Session, lake_root: Path) -> None:
    _run(lake_session, lake_root)
    instruments = load_instrument_catalog(lake_session)
    assert [i.instrument_id for i in instruments] == ["BTA-DEMO-13S", "BTA-DEMO-52S", "OTA-DEMO-2A"]
    assert all(i.is_synthetic for i in instruments)
    assert load_cash_position(lake_session, DEFAULT_AS_OF, "BQ-A").is_synthetic
    assert all(f.is_synthetic for f in load_cash_flows(lake_session, DEFAULT_AS_OF, 30, "BQ-A"))


def test_several_entities_require_a_choice(lake_session: Session, lake_root: Path) -> None:
    _run(lake_session, lake_root)
    with pytest.raises(AmbiguousEntityError, match="BQ-A, BQ-B, BQ-C, BQ-D"):
        load_cash_position(lake_session, DEFAULT_AS_OF)
    with pytest.raises(CashPositionNotFoundError, match="BQ-Z"):
        load_cash_position(lake_session, DEFAULT_AS_OF, "BQ-Z")
    assert len(load_entities(lake_session)) == 4


def test_unknown_cutoff_is_an_explicit_error(lake_session: Session) -> None:
    with pytest.raises(CashPositionNotFoundError):
        load_cash_position(lake_session, date(2020, 1, 1))


# --- Échéancier (cas calculés à la main)


def test_ladder_accumulates_day_by_day() -> None:
    flows = [_flow(0, "-10"), _flow(2, "-80.25"), _flow(2, "5"), _flow(3, "50")]
    ladder = compute_cash_position_ladder(_position(), flows, 3)

    assert [d.closing_liquidity for d in ladder.days] == [
        Decimal("90"),
        Decimal("90"),
        Decimal("14.75"),
        Decimal("64.75"),
    ]
    assert (ladder.total_inflows, ladder.total_outflows) == (Decimal("55"), Decimal("90.25"))
    assert ladder.lowest_day.horizon_day == 2


def test_ladder_without_flow_keeps_the_opening_position() -> None:
    ladder = compute_cash_position_ladder(_position(), [], 1)
    assert [d.closing_liquidity for d in ladder.days] == [Decimal(100), Decimal(100)]


@pytest.mark.parametrize("day", [-1, 4])
def test_ladder_refuses_a_flow_outside_the_window(day: int) -> None:
    with pytest.raises(ValueError, match="hors de la fenêtre"):
        compute_cash_position_ladder(_position(), [_flow(day, "1")], 3)
