"""Ingestion batch de la couche Bronze (ADR 0002, ticket T1.1).

Dépose les fichiers d'une source batch sous data/lake/bronze/<dataset>/<batch_id>/
sans jamais les modifier (write-once), enregistre un BronzeRegistryEntry et un
LineageEvent **par fichier traité** (succès ou échec), et refuse explicitement
tout dataset non référencé dans pipeline.lake.catalog.CATALOG.

Chaque fichier est traité dans sa propre unité de travail (copie physique +
enregistrement + commit), de sorte qu'un échec sur un fichier d'un lot
n'invalide jamais les fichiers déjà traités avec succès dans le même lot
(aucun fichier orphelin sur disque sans entrée de registre correspondante —
cf. revue T1.1, motif 4). Le statut global du lot est `success` (tout a
réussi), `partial` (succès et échecs mélangés) ou `failed` (tout a échoué).
"""

from __future__ import annotations

import hashlib
import shutil
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from pipeline.common.logging import get_logger
from pipeline.lake.catalog import require_known_dataset
from pipeline.lake.interfaces import LakeSource, LocalDirectorySource, SourceFile
from pipeline.lake.models import (
    BronzeRegistryEntry,
    Layer,
    LineageEvent,
    LineageOperation,
    LineageStatus,
)

logger = get_logger(__name__)

LAKE_ROOT = Path(__file__).resolve().parents[2] / "data" / "lake" / "bronze"


def compute_checksum(path: Path) -> str:
    """SHA-256 du contenu du fichier (lecture par blocs, fichiers volumineux compris)."""
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass
class BronzeFileResult:
    original_name: str
    checksum: str
    bronze_path: Path
    already_registered: bool


@dataclass
class BronzeFileFailure:
    original_name: str
    error: str


@dataclass
class BronzeIngestResult:
    dataset: str
    batch_id: str
    files: list[BronzeFileResult] = field(default_factory=list)
    failures: list[BronzeFileFailure] = field(default_factory=list)
    status: LineageStatus = LineageStatus.failed

    @property
    def row_count(self) -> int:
        return len(self.files)


def _destination_dir(dataset: str, batch_id: str, *, lake_root: Path) -> Path:
    return lake_root / dataset / batch_id


def _ingest_file(
    session: Session,
    *,
    dataset: str,
    batch_id: str,
    source_file: SourceFile,
    lake_root: Path,
) -> BronzeFileResult:
    checksum = compute_checksum(source_file.path)

    # Idempotence composite (dataset, checksum) : deux datasets différents
    # peuvent légitimement partager un fichier au contenu identique.
    existing = (
        session.query(BronzeRegistryEntry).filter_by(dataset=dataset, checksum=checksum).first()
    )
    if existing is not None:
        logger.info(
            "bronze_ingest_skipped_duplicate",
            dataset=dataset,
            batch_id=batch_id,
            checksum=checksum,
            existing_path=existing.file_path,
        )
        return BronzeFileResult(
            original_name=source_file.original_name,
            checksum=checksum,
            bronze_path=Path(existing.file_path),
            already_registered=True,
        )

    dest_dir = _destination_dir(dataset, batch_id, lake_root=lake_root)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / source_file.original_name
    shutil.copy2(source_file.path, dest_path)

    registry_entry = BronzeRegistryEntry(
        dataset=dataset,
        batch_id=batch_id,
        file_path=str(dest_path),
        original_name=source_file.original_name,
        checksum=checksum,
        size_bytes=dest_path.stat().st_size,
    )
    session.add(registry_entry)

    return BronzeFileResult(
        original_name=source_file.original_name,
        checksum=checksum,
        bronze_path=dest_path,
        already_registered=False,
    )


def _resolve_files_to_ingest(source_path: Path, source: LakeSource | None) -> list[SourceFile]:
    if source is None and source_path.is_file():
        return [SourceFile(path=source_path, original_name=source_path.name)]
    lake_source = source or LocalDirectorySource(directory=source_path)
    return list(lake_source.fetch_batch())


def ingest_batch(
    dataset: str,
    source_path: Path,
    *,
    session: Session,
    source: LakeSource | None = None,
    actor: str = "pipeline.lake.bronze_ingest",
    lake_root: Path = LAKE_ROOT,
) -> BronzeIngestResult:
    """Ingère en bronze tous les fichiers d'une source batch pour `dataset`.

    Chaque fichier est traité, enregistré et commité indépendamment (voir le
    docstring du module) : cette fonction COMMIT la session après chaque
    fichier, succès ou échec. L'appelant n'a pas à gérer le commit/rollback
    lui-même pour ce lot.
    """
    require_known_dataset(dataset)

    batch_id = str(uuid.uuid4())
    files_to_ingest = _resolve_files_to_ingest(source_path, source)

    result = BronzeIngestResult(dataset=dataset, batch_id=batch_id)

    for source_file in files_to_ingest:
        started_at = datetime.now(UTC)
        try:
            file_result = _ingest_file(
                session,
                dataset=dataset,
                batch_id=batch_id,
                source_file=source_file,
                lake_root=lake_root,
            )
            session.add(
                LineageEvent(
                    event_id=str(uuid.uuid4()),
                    batch_id=batch_id,
                    dataset=dataset,
                    layer=Layer.bronze,
                    operation=LineageOperation.ingest,
                    upstream_ref=str(source_file.path),
                    row_count=1,
                    checksum=file_result.checksum,
                    actor=actor,
                    started_at=started_at,
                    finished_at=datetime.now(UTC),
                    status=LineageStatus.success,
                )
            )
            session.commit()
            result.files.append(file_result)
            logger.info(
                "bronze_file_ingested",
                dataset=dataset,
                batch_id=batch_id,
                file=source_file.original_name,
                checksum=file_result.checksum,
                already_registered=file_result.already_registered,
            )
        except Exception as exc:
            session.rollback()
            logger.error(
                "bronze_file_ingest_failed",
                dataset=dataset,
                batch_id=batch_id,
                file=source_file.original_name,
                exc_info=True,
            )
            session.add(
                LineageEvent(
                    event_id=str(uuid.uuid4()),
                    batch_id=batch_id,
                    dataset=dataset,
                    layer=Layer.bronze,
                    operation=LineageOperation.ingest,
                    upstream_ref=str(source_file.path),
                    row_count=0,
                    checksum=None,
                    actor=actor,
                    started_at=started_at,
                    finished_at=datetime.now(UTC),
                    status=LineageStatus.failed,
                )
            )
            session.commit()
            result.failures.append(
                BronzeFileFailure(original_name=source_file.original_name, error=str(exc))
            )

    if result.failures and result.files:
        result.status = LineageStatus.partial
    elif result.failures:
        result.status = LineageStatus.failed
    else:
        result.status = LineageStatus.success

    logger.info(
        "bronze_ingest_completed",
        dataset=dataset,
        batch_id=batch_id,
        row_count=result.row_count,
        failed_count=len(result.failures),
        status=result.status,
    )

    return result
