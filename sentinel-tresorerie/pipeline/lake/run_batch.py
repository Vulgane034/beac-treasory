"""Enchaîne Bronze -> Silver -> Gold pour les fichiers `<dataset>.csv`.

Usage : python -m pipeline.lake.run_batch [--source data/synthetic]

Le fictif et le réel ne partagent jamais un dossier : les jeux classés « publique » dans le
catalogue (données de marché) sont lus dans data/reference/marche, les autres dans `source`.

Un seul rejet en silver bloque la publication : une sortie de trésorerie manquante
surestimerait la liquidité affichée sans que l'utilisateur le voie.
"""

from __future__ import annotations

import argparse
import sys
import uuid
from collections.abc import Sequence
from pathlib import Path

from sqlalchemy.orm import Session

from pipeline.chargement.db import SessionLocal
from pipeline.common.logging import configure_logging
from pipeline.lake.bronze_ingest import LAKE_ROOT, ingest_batch
from pipeline.lake.catalog import CATALOG
from pipeline.lake.gold_build import GoldConsistencyError, GoldPublishResult, publish_gold
from pipeline.lake.models import LineageStatus
from pipeline.lake.silver_conform import conform_dataset

DEFAULT_SOURCE = Path(__file__).resolve().parents[2] / "data" / "synthetic"
MARKET_SOURCE = Path(__file__).resolve().parents[2] / "data" / "reference" / "marche"


class BatchRejectedError(RuntimeError):
    """Un fichier manque ou contient des rejets : rien n'est publié en gold."""


def run_batch(
    source_dir: Path,
    *,
    session: Session,
    lake_root: Path = LAKE_ROOT,
    market_dir: Path = MARKET_SOURCE,
) -> GoldPublishResult:
    paths = {
        name: (market_dir if entry.classification == "publique" else source_dir) / f"{name}.csv"
        for name, entry in CATALOG.items()
    }
    missing = [str(path) for path in paths.values() if not path.is_file()]
    if missing:
        raise BatchRejectedError(f"Fichiers absents : {', '.join(missing)}")

    rejects = []
    for dataset, path in paths.items():
        ingested = ingest_batch(dataset, path, session=session, lake_root=lake_root)
        if ingested.status != LineageStatus.success:
            raise BatchRejectedError(f"Ingestion bronze en échec pour {dataset}")
        conformed = conform_dataset(dataset, ingested.batch_id, session=session)
        if conformed.status != LineageStatus.success:
            rejects.append(f"{dataset} ({conformed.quarantined_count}, lot {ingested.batch_id})")
    if rejects:
        raise BatchRejectedError(f"Rejets à examiner dans silver.quarantine : {', '.join(rejects)}")
    return publish_gold(str(uuid.uuid4()), session=session)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Exécute le pipeline Bronze -> Silver -> Gold")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    args = parser.parse_args(argv)
    configure_logging()
    with SessionLocal() as session:
        try:
            result = run_batch(args.source, session=session)
        except (BatchRejectedError, GoldConsistencyError) as error:
            print(f"ÉCHEC : {error}", file=sys.stderr)
            return 1
    print(f"Gold publié (lot {result.batch_id}) : {result.row_counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
