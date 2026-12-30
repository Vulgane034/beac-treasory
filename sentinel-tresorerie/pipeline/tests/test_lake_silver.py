"""Tests du ticket T1.2 — conformité Silver (pipeline/lake/silver_conform.py)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from pipeline.lake.bronze_ingest import ingest_batch
from pipeline.lake.catalog import UnknownDatasetError
from pipeline.lake.models import BronzeRegistryEntry, LineageStatus
from pipeline.lake.silver_conform import conform_dataset
from pipeline.lake.silver_models import CashFlowSilver, CashPositionSilver, InstrumentSilver
from pipeline.lake.silver_models import SilverQuarantineEntry as Quarantine


def _write(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


def _ingest(
    session: Session, lake_root: Path, dataset: str, content: str, filename: str = "data.csv"
) -> str:
    src_dir = lake_root.parent / "src" / str(uuid.uuid4())
    src_dir.mkdir(parents=True)
    _write(src_dir / filename, content)
    result = ingest_batch(dataset, src_dir, session=session, lake_root=lake_root)
    return result.batch_id


def _manual_bronze_file(
    session: Session,
    lake_root: Path,
    dataset: str,
    batch_id: str,
    content: str,
    deposited_at: datetime,
) -> None:
    """Dépose un fichier bronze directement (contourne ingest_batch) pour
    contrôler précisément `deposited_at`, nécessaire aux tests de
    déduplication/supersession par horodatage."""
    lake_root.mkdir(parents=True, exist_ok=True)
    path = lake_root / f"{uuid.uuid4()}.csv"
    path.write_text(content, encoding="utf-8")
    session.add(
        BronzeRegistryEntry(
            dataset=dataset,
            batch_id=batch_id,
            file_path=str(path),
            original_name=path.name,
            checksum=uuid.uuid4().hex,
            size_bytes=path.stat().st_size,
            deposited_at=deposited_at,
        )
    )
    session.commit()


CASH_FLOW_HEADER = (
    "flow_id,flow_date,direction,amount,currency,category,certainty,"
    "source_dataset,is_synthetic\n"
)
CASH_POSITION_HEADER = (
    "position_id,entity_id,as_of_date,currency,available_liquidity,mobilizable_liquidity,"
    "source_dataset,is_synthetic\n"
)
INSTRUMENT_HEADER = (
    "instrument_id,instrument_type,issuer_country,nominal_unit,tenor_days,rate_pct,"
    "price_pct,issue_date,maturity_date,day_count_convention,fee_bps,is_synthetic\n"
)


def test_conform_dataset_all_valid_batch_cash_flow(lake_session: Session, lake_root: Path) -> None:
    content = CASH_FLOW_HEADER + (
        "f1,2026-12-01,inflow,100.50,XAF,vente,contractual,gen_v1,true\n"
        "f2,2026-12-02,outflow,50,XAF,achat,behavioral,gen_v1,true\n"
    )
    batch_id = _ingest(lake_session, lake_root, "treasury_cash_flow", content)

    result = conform_dataset("treasury_cash_flow", batch_id, session=lake_session)

    assert result.status == LineageStatus.success
    assert result.valid_count == 2
    assert result.quarantined_count == 0
    assert lake_session.query(CashFlowSilver).count() == 2
    assert lake_session.query(Quarantine).count() == 0


def test_conform_dataset_mixed_batch_cash_flow(lake_session: Session, lake_root: Path) -> None:
    content = CASH_FLOW_HEADER + (
        "f1,2026-12-01,inflow,100.50,XAF,vente,contractual,gen_v1,true\n"
        "f2,2026-12-02,outflow,-5,XAF,achat,behavioral,gen_v1,true\n"  # amount < 0
        "f3,2026-12-03,sideways,10,XAF,test,contractual,gen_v1,true\n"  # direction invalide
    )
    batch_id = _ingest(lake_session, lake_root, "treasury_cash_flow", content)

    result = conform_dataset("treasury_cash_flow", batch_id, session=lake_session)

    assert result.status == LineageStatus.partial
    assert result.valid_count == 1
    assert result.quarantined_count == 2
    silver_rows = lake_session.query(CashFlowSilver).all()
    assert [r.flow_id for r in silver_rows] == ["f1"]
    quarantined_refs = {q.row_ref for q in lake_session.query(Quarantine).all()}
    assert quarantined_refs == {"f2", "f3"}


def test_conform_dataset_all_invalid_batch_cash_flow(
    lake_session: Session, lake_root: Path
) -> None:
    content = CASH_FLOW_HEADER + ("f1,2026-12-01,sideways,-1,USD,,contractual,gen_v1,maybe\n")
    batch_id = _ingest(lake_session, lake_root, "treasury_cash_flow", content)

    result = conform_dataset("treasury_cash_flow", batch_id, session=lake_session)

    assert result.status == LineageStatus.failed
    assert result.valid_count == 0
    assert result.quarantined_count > 0
    assert lake_session.query(CashFlowSilver).count() == 0


def test_conform_dataset_cash_position_cross_field_check(
    lake_session: Session, lake_root: Path
) -> None:
    content = CASH_POSITION_HEADER + (
        "p1,BQ-A,2026-12-01,XAF,10000000000,6000000000,gen_v1,true\n"  # valide
        "p2,BQ-A,2026-12-01,XAF,5000000000,8000000000,gen_v1,true\n"  # mobilisable > disponible
    )
    batch_id = _ingest(lake_session, lake_root, "treasury_cash_position", content)

    result = conform_dataset("treasury_cash_position", batch_id, session=lake_session)

    assert result.valid_count == 1
    assert result.quarantined_count == 1
    silver_rows = lake_session.query(CashPositionSilver).all()
    assert [r.position_id for r in silver_rows] == ["p1"]
    quarantine = lake_session.query(Quarantine).one()
    assert quarantine.row_ref == "p2"
    assert "available_liquidity" in quarantine.rule_violated or "mobilizable" in quarantine.message


def test_conform_dataset_instrument_date_and_int_checks(
    lake_session: Session, lake_root: Path
) -> None:
    # OTA-GA-2A : maturity_date < issue_date. BTA-CG-X : tenor_days négatif.
    content = INSTRUMENT_HEADER + (
        "BTA-CM-13S,BTA,CM,1000000,91,4.80,,2026-12-01,2027-03-02,ACT/360,5,true\n"
        "OTA-GA-2A,OTA,GA,10000,730,8.20,,2026-01-01,2025-01-01,ACT/360,10,true\n"
        "BTA-CG-X,BTA,CG,1000000,-10,9.00,,2026-12-01,2027-03-02,ACT/360,5,true\n"
    )
    batch_id = _ingest(lake_session, lake_root, "treasury_instrument_catalog", content)

    result = conform_dataset("treasury_instrument_catalog", batch_id, session=lake_session)

    assert result.valid_count == 1
    assert result.quarantined_count == 2
    silver_rows = lake_session.query(InstrumentSilver).all()
    assert [r.instrument_id for r in silver_rows] == ["BTA-CM-13S"]
    quarantined_refs = {q.row_ref for q in lake_session.query(Quarantine).all()}
    assert quarantined_refs == {"OTA-GA-2A", "BTA-CG-X"}


def test_conform_dataset_is_idempotent_on_same_batch_id(
    lake_session: Session, lake_root: Path
) -> None:
    content = CASH_FLOW_HEADER + (
        "f1,2026-12-01,inflow,100.50,XAF,vente,contractual,gen_v1,true\n"
        "f2,2026-12-02,outflow,-5,XAF,achat,behavioral,gen_v1,true\n"
    )
    batch_id = _ingest(lake_session, lake_root, "treasury_cash_flow", content)

    first = conform_dataset("treasury_cash_flow", batch_id, session=lake_session)
    second = conform_dataset("treasury_cash_flow", batch_id, session=lake_session)

    # Le résultat de validation est stable d'un rejouage à l'autre...
    assert second.valid_count == first.valid_count == 1
    assert second.quarantined_count == first.quarantined_count == 1
    # ...mais rien n'est dupliqué en base (idempotence réelle de l'écriture).
    assert lake_session.query(CashFlowSilver).count() == 1
    assert lake_session.query(Quarantine).count() == 1


def test_conform_dataset_deduplicates_by_latest_bronze_version_within_batch(
    lake_session: Session, lake_root: Path
) -> None:
    batch_id = str(uuid.uuid4())
    older = CASH_FLOW_HEADER + "f1,2026-12-01,inflow,100,XAF,vente,contractual,gen_v1,true\n"
    newer = CASH_FLOW_HEADER + "f1,2026-12-01,inflow,250,XAF,vente,contractual,gen_v1,true\n"

    _manual_bronze_file(
        lake_session,
        lake_root,
        "treasury_cash_flow",
        batch_id,
        older,
        deposited_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    _manual_bronze_file(
        lake_session,
        lake_root,
        "treasury_cash_flow",
        batch_id,
        newer,
        deposited_at=datetime(2026, 1, 2, tzinfo=UTC),
    )

    result = conform_dataset("treasury_cash_flow", batch_id, session=lake_session)

    assert result.valid_count == 1  # une seule ligne retenue (dédupliquée), pas deux
    row = lake_session.query(CashFlowSilver).one()
    assert str(row.amount) == "250.00" or float(row.amount) == 250.0


def test_conform_dataset_quarantines_duplicate_identity_with_identical_bronze_timestamp(
    lake_session: Session, lake_root: Path
) -> None:
    """Revue T1.2 (motif de rejet) : deux lignes de même identité partageant un
    horodatage bronze strictement identique ne doivent JAMAIS disparaître
    silencieusement — l'une des deux est retenue (tie-break documenté), l'autre
    est explicitement mise en quarantaine."""
    batch_id = str(uuid.uuid4())
    same_timestamp = datetime(2026, 1, 1, tzinfo=UTC)
    content = CASH_FLOW_HEADER + (
        "f1,2026-12-01,inflow,100,XAF,vente,contractual,gen_v1,true\n"
        "f1,2026-12-01,inflow,200,XAF,vente,contractual,gen_v1,true\n"
    )

    _manual_bronze_file(
        lake_session,
        lake_root,
        "treasury_cash_flow",
        batch_id,
        content,
        deposited_at=same_timestamp,
    )

    result = conform_dataset("treasury_cash_flow", batch_id, session=lake_session)

    # Une seule ligne retenue en silver, mais la seconde est TRACÉE, pas perdue.
    assert lake_session.query(CashFlowSilver).count() == 1
    assert result.valid_count == 1
    assert result.quarantined_count == 1
    quarantine_entry = lake_session.query(Quarantine).one()
    assert quarantine_entry.row_ref == "f1"
    assert quarantine_entry.rule_violated == "duplicate_identity_same_bronze_timestamp"


def test_conform_dataset_cross_batch_supersession_by_newer_bronze_only(
    lake_session: Session, lake_root: Path
) -> None:
    older_batch = str(uuid.uuid4())
    newer_batch = str(uuid.uuid4())
    content_v1 = CASH_FLOW_HEADER + "f1,2026-12-01,inflow,100,XAF,vente,contractual,gen_v1,true\n"
    content_v2 = CASH_FLOW_HEADER + "f1,2026-12-01,inflow,999,XAF,vente,contractual,gen_v1,true\n"

    _manual_bronze_file(
        lake_session,
        lake_root,
        "treasury_cash_flow",
        older_batch,
        content_v1,
        deposited_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    conform_dataset("treasury_cash_flow", older_batch, session=lake_session)
    assert float(lake_session.query(CashFlowSilver).one().amount) == 100.0

    # Un batch plus ANCIEN que ce qui est déjà en silver ne doit RIEN écraser.
    stale_batch = str(uuid.uuid4())
    _manual_bronze_file(
        lake_session,
        lake_root,
        "treasury_cash_flow",
        stale_batch,
        content_v2,
        deposited_at=datetime(2025, 1, 1, tzinfo=UTC),
    )
    conform_dataset("treasury_cash_flow", stale_batch, session=lake_session)
    assert float(lake_session.query(CashFlowSilver).one().amount) == 100.0

    # Un batch plus RÉCENT doit superseder la version en silver.
    _manual_bronze_file(
        lake_session,
        lake_root,
        "treasury_cash_flow",
        newer_batch,
        content_v2,
        deposited_at=datetime(2026, 6, 1, tzinfo=UTC),
    )
    conform_dataset("treasury_cash_flow", newer_batch, session=lake_session)
    assert float(lake_session.query(CashFlowSilver).one().amount) == 999.0
    assert lake_session.query(CashFlowSilver).count() == 1


def test_conform_dataset_rejects_unknown_dataset(lake_session: Session) -> None:
    with pytest.raises(UnknownDatasetError):
        conform_dataset("dataset_non_catalogue", str(uuid.uuid4()), session=lake_session)


def test_conform_dataset_raises_when_no_bronze_files_for_batch(lake_session: Session) -> None:
    with pytest.raises(ValueError, match="Aucun fichier bronze"):
        conform_dataset("treasury_cash_flow", str(uuid.uuid4()), session=lake_session)


def test_cross_field_check_survives_a_null_amount_elsewhere_in_batch(
    lake_session: Session, lake_root: Path
) -> None:
    """Un montant vide sur une ligne ne doit jamais désactiver la contrainte
    `mobilizable <= available` pour les autres lignes du lot."""
    content = CASH_POSITION_HEADER + (
        "p1,BQ-A,2026-12-01,XAF,10,6,gen_v1,true\n"
        "p2,BQ-A,2026-12-01,XAF,5,8,gen_v1,true\n"  # mobilisable > disponible
        "p3,BQ-A,2026-12-01,XAF,,8,gen_v1,true\n"  # montant manquant
    )
    batch_id = _ingest(lake_session, lake_root, "treasury_cash_position", content)

    result = conform_dataset("treasury_cash_position", batch_id, session=lake_session)

    assert [r.position_id for r in lake_session.query(CashPositionSilver)] == ["p1"]
    assert {q.row_ref for q in lake_session.query(Quarantine)} == {"p2", "p3"}
    assert (result.valid_count, result.quarantined_count) == (1, 2)


@pytest.mark.parametrize("missing", ["amount", "flow_id"])
def test_missing_required_column_quarantines_the_whole_batch(
    lake_session: Session, lake_root: Path, missing: str
) -> None:
    values = dict(
        zip(
            CASH_FLOW_HEADER.strip().split(","),
            "f1,2026-12-01,inflow,1,XAF,vente,contractual,gen_v1,true".split(","),
            strict=True,
        )
    )
    del values[missing]
    content = ",".join(values) + "\n" + ",".join(values.values()) + "\n"
    batch_id = _ingest(lake_session, lake_root, "treasury_cash_flow", content)

    result = conform_dataset("treasury_cash_flow", batch_id, session=lake_session)

    assert result.status == LineageStatus.failed
    assert lake_session.query(CashFlowSilver).count() == 0
    entry = lake_session.query(Quarantine).one()
    assert (entry.row_ref, entry.rule_violated) == ("batch", "missing_required_column")
    assert missing in entry.message


def test_non_synthetic_row_is_quarantined(lake_session: Session, lake_root: Path) -> None:
    content = CASH_FLOW_HEADER + (
        "f1,2026-12-01,inflow,1,XAF,vente,contractual,gen_v1,true\n"
        "f2,2026-12-01,inflow,1,XAF,vente,contractual,gen_v1,false\n"
    )
    batch_id = _ingest(lake_session, lake_root, "treasury_cash_flow", content)

    conform_dataset("treasury_cash_flow", batch_id, session=lake_session)

    assert [r.flow_id for r in lake_session.query(CashFlowSilver)] == ["f1"]
    assert lake_session.query(Quarantine).one().row_ref == "f2"


def test_non_finite_amount_is_quarantined(lake_session: Session, lake_root: Path) -> None:
    content = CASH_FLOW_HEADER + "f1,2026-12-01,inflow,Infinity,XAF,v,contractual,gen_v1,true\n"
    batch_id = _ingest(lake_session, lake_root, "treasury_cash_flow", content)

    result = conform_dataset("treasury_cash_flow", batch_id, session=lake_session)

    assert result.valid_count == 0
    assert lake_session.query(Quarantine).count() >= 1


@pytest.mark.parametrize("conform_first_batch", [True, False])
def test_reingesting_a_known_file_can_be_conformed_without_duplicates(
    lake_session: Session, lake_root: Path, conform_first_batch: bool
) -> None:
    """Le registre bronze garde le lot d'origine : le nouveau lot doit retrouver
    son fichier par checksum, y compris si le premier lot n'a jamais été conformé."""
    content = CASH_FLOW_HEADER + "f1,2026-12-01,inflow,1,XAF,vente,contractual,gen_v1,true\n"
    first = _ingest(lake_session, lake_root, "treasury_cash_flow", content)
    if conform_first_batch:
        conform_dataset("treasury_cash_flow", first, session=lake_session)
    second = _ingest(lake_session, lake_root, "treasury_cash_flow", content)

    result = conform_dataset("treasury_cash_flow", second, session=lake_session)

    assert result.status == LineageStatus.success
    assert lake_session.query(CashFlowSilver).count() == 1


@pytest.mark.parametrize(
    ("dataset", "header"),
    [
        ("treasury_cash_flow", CASH_FLOW_HEADER),
        ("treasury_cash_position", CASH_POSITION_HEADER),
        ("treasury_instrument_catalog", INSTRUMENT_HEADER),
    ],
)
def test_header_only_file_is_reported_not_crashing(
    lake_session: Session, lake_root: Path, dataset: str, header: str
) -> None:
    batch_id = _ingest(lake_session, lake_root, dataset, header)

    result = conform_dataset(dataset, batch_id, session=lake_session)

    assert result.status == LineageStatus.failed
    assert lake_session.query(Quarantine).one().rule_violated == "empty_batch"
