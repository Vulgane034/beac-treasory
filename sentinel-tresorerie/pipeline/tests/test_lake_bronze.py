"""Tests du ticket T1.1 — ingestion Bronze (pipeline/lake/bronze_ingest.py)."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from pipeline.lake.bronze_ingest import compute_checksum, ingest_batch
from pipeline.lake.catalog import UnknownDatasetError, require_known_dataset
from pipeline.lake.models import BronzeRegistryEntry, LineageEvent, LineageStatus


def _write(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


def test_require_known_dataset_accepts_catalog_entry() -> None:
    entry = require_known_dataset("treasury_cash_flow")
    assert entry.name == "treasury_cash_flow"


def test_require_known_dataset_rejects_unknown_dataset() -> None:
    with pytest.raises(UnknownDatasetError):
        require_known_dataset("dataset_non_catalogue")


def test_compute_checksum_is_stable_and_content_sensitive(tmp_path: Path) -> None:
    file_a = _write(tmp_path / "a.csv", "flow_id,amount\n1,100\n")
    file_b = _write(tmp_path / "b.csv", "flow_id,amount\n1,100\n")
    file_c = _write(tmp_path / "c.csv", "flow_id,amount\n1,200\n")

    assert compute_checksum(file_a) == compute_checksum(file_b)
    assert compute_checksum(file_a) != compute_checksum(file_c)


def test_ingest_batch_rejects_dataset_not_in_catalog(
    tmp_path: Path, lake_session: Session, lake_root: Path
) -> None:
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    _write(source_dir / "f.csv", "a,b\n1,2\n")

    with pytest.raises(UnknownDatasetError):
        ingest_batch("dataset_non_catalogue", source_dir, session=lake_session, lake_root=lake_root)


def test_ingest_batch_registers_file_and_lineage_event(
    tmp_path: Path, lake_session: Session, lake_root: Path
) -> None:
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    _write(source_dir / "cash_flow.csv", "flow_id,amount\n1,100\n")

    result = ingest_batch(
        "treasury_cash_flow", source_dir, session=lake_session, lake_root=lake_root
    )

    assert result.status == LineageStatus.success
    assert result.row_count == 1
    assert result.failures == []
    assert result.files[0].already_registered is False
    assert result.files[0].bronze_path.exists()
    assert result.files[0].bronze_path.read_text(encoding="utf-8") == "flow_id,amount\n1,100\n"

    registry_rows = lake_session.query(BronzeRegistryEntry).all()
    assert len(registry_rows) == 1
    assert registry_rows[0].dataset == "treasury_cash_flow"
    assert registry_rows[0].batch_id == result.batch_id

    lineage_rows = lake_session.query(LineageEvent).all()
    assert len(lineage_rows) == 1
    assert lineage_rows[0].operation.value == "ingest"
    assert lineage_rows[0].layer.value == "bronze"
    assert lineage_rows[0].status == LineageStatus.success
    assert lineage_rows[0].row_count == 1
    assert lineage_rows[0].checksum == result.files[0].checksum


def test_ingest_batch_is_idempotent_on_identical_content(
    tmp_path: Path, lake_session: Session, lake_root: Path
) -> None:
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    _write(source_dir / "cash_flow.csv", "flow_id,amount\n1,100\n")

    first = ingest_batch(
        "treasury_cash_flow", source_dir, session=lake_session, lake_root=lake_root
    )
    second = ingest_batch(
        "treasury_cash_flow", source_dir, session=lake_session, lake_root=lake_root
    )

    assert first.files[0].already_registered is False
    assert second.files[0].already_registered is True
    # Un seul fichier physique et une seule ligne de registre bronze au total.
    assert lake_session.query(BronzeRegistryEntry).count() == 1
    # Mais un lineage_event par tentative (traçabilité de chaque run, même sans
    # nouveau fichier physique).
    assert lake_session.query(LineageEvent).count() == 2


def test_ingest_batch_allows_identical_content_across_different_datasets(
    tmp_path: Path, lake_session: Session, lake_root: Path
) -> None:
    """Revue T1.1, motif 3 : la contrainte d'unicité est (dataset, checksum),
    pas une unicité globale sur le seul checksum."""
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    _write(source_dir / "identical.csv", "a,b\n1,2\n")

    result_a = ingest_batch(
        "treasury_cash_flow", source_dir, session=lake_session, lake_root=lake_root
    )
    result_b = ingest_batch(
        "treasury_cash_position", source_dir, session=lake_session, lake_root=lake_root
    )

    assert result_a.status == LineageStatus.success
    assert result_b.status == LineageStatus.success
    assert result_a.files[0].already_registered is False
    assert result_b.files[0].already_registered is False
    assert lake_session.query(BronzeRegistryEntry).count() == 2


def test_ingest_batch_never_mutates_an_existing_bronze_file(
    tmp_path: Path, lake_session: Session, lake_root: Path
) -> None:
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    _write(source_dir / "cash_flow.csv", "flow_id,amount\n1,100\n")

    result = ingest_batch(
        "treasury_cash_flow", source_dir, session=lake_session, lake_root=lake_root
    )
    original_mtime = result.files[0].bronze_path.stat().st_mtime

    # Deuxième lot (même contenu) : le fichier déjà déposé n'est jamais réécrit.
    ingest_batch("treasury_cash_flow", source_dir, session=lake_session, lake_root=lake_root)

    assert result.files[0].bronze_path.stat().st_mtime == original_mtime


def test_ingest_batch_accepts_a_single_file_as_source(
    tmp_path: Path, lake_session: Session, lake_root: Path
) -> None:
    single_file = _write(tmp_path / "position.csv", "position_id,amount\n1,10000000000\n")

    result = ingest_batch(
        "treasury_cash_position", single_file, session=lake_session, lake_root=lake_root
    )

    assert result.row_count == 1
    assert result.files[0].original_name == "position.csv"


def test_ingest_batch_partial_failure_does_not_orphan_already_ingested_files(
    tmp_path: Path, lake_session: Session, lake_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Revue T1.1, motif 4 : un échec sur un fichier du lot ne doit jamais
    invalider ou laisser orphelin un fichier déjà traité avec succès dans le
    même lot."""
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    _write(source_dir / "a_good.csv", "flow_id,amount\n1,100\n")
    _write(source_dir / "b_bad.csv", "flow_id,amount\n2,200\n")

    import pipeline.lake.bronze_ingest as bronze_ingest_module

    original_checksum = bronze_ingest_module.compute_checksum

    def flaky_checksum(path: Path) -> str:
        if path.name == "b_bad.csv":
            raise OSError("fichier source inaccessible (simulation de test)")
        return original_checksum(path)

    monkeypatch.setattr(bronze_ingest_module, "compute_checksum", flaky_checksum)

    result = ingest_batch(
        "treasury_cash_flow", source_dir, session=lake_session, lake_root=lake_root
    )

    assert result.status == LineageStatus.partial
    assert len(result.files) == 1
    assert result.files[0].original_name == "a_good.csv"
    assert len(result.failures) == 1
    assert result.failures[0].original_name == "b_bad.csv"

    # Le fichier bien traité reste enregistré (pas d'orphelin, pas de rollback
    # global sur l'échec du second fichier).
    registry_rows = lake_session.query(BronzeRegistryEntry).all()
    assert len(registry_rows) == 1
    assert registry_rows[0].original_name == "a_good.csv"
    assert result.files[0].bronze_path.exists()

    # Un lineage_event par fichier, y compris l'échec (traçabilité complète).
    lineage_rows = lake_session.query(LineageEvent).all()
    assert len(lineage_rows) == 2
    statuses = {row.status for row in lineage_rows}
    assert statuses == {LineageStatus.success, LineageStatus.failed}


def test_ingest_batch_continues_past_a_mid_batch_failure(
    tmp_path: Path, lake_session: Session, lake_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Revue T1.1 (2e passe), observation mineure : un échec au milieu d'un lot
    ne doit pas seulement préserver le(s) fichier(s) qui le précèdent, il doit
    aussi laisser traiter le(s) fichier(s) qui le suivent dans le même lot."""
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    _write(source_dir / "a_first.csv", "a,b\n1,2\n")
    _write(source_dir / "m_middle_bad.csv", "a,b\n3,4\n")
    _write(source_dir / "z_last.csv", "a,b\n5,6\n")

    import pipeline.lake.bronze_ingest as bronze_ingest_module

    original_checksum = bronze_ingest_module.compute_checksum

    def flaky_checksum(path: Path) -> str:
        if path.name == "m_middle_bad.csv":
            raise OSError("fichier source inaccessible (simulation de test)")
        return original_checksum(path)

    monkeypatch.setattr(bronze_ingest_module, "compute_checksum", flaky_checksum)

    result = ingest_batch(
        "treasury_cash_flow", source_dir, session=lake_session, lake_root=lake_root
    )

    assert result.status == LineageStatus.partial
    assert {f.original_name for f in result.files} == {"a_first.csv", "z_last.csv"}
    assert {f.original_name for f in result.failures} == {"m_middle_bad.csv"}
    assert lake_session.query(BronzeRegistryEntry).count() == 2
    assert lake_session.query(LineageEvent).count() == 3


def test_ingest_batch_creates_one_lineage_event_per_file_in_a_multi_file_batch(
    tmp_path: Path, lake_session: Session, lake_root: Path
) -> None:
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    _write(source_dir / "f1.csv", "a,b\n1,2\n")
    _write(source_dir / "f2.csv", "a,b\n3,4\n")
    _write(source_dir / "f3.csv", "a,b\n5,6\n")

    result = ingest_batch(
        "treasury_cash_flow", source_dir, session=lake_session, lake_root=lake_root
    )

    assert result.row_count == 3
    lineage_rows = lake_session.query(LineageEvent).all()
    assert len(lineage_rows) == 3
    assert {row.row_count for row in lineage_rows} == {1}
    checksums = {row.checksum for row in lineage_rows}
    assert checksums == {f.checksum for f in result.files}
