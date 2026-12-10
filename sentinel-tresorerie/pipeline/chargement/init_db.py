"""Cree les tables (si absentes) et charge le referentiel pays/maturites.

Usage : python -m pipeline.chargement.init_db
"""

import csv
from pathlib import Path

from pipeline.chargement.db import SessionLocal, engine
from pipeline.chargement.models import Base, Emetteur
from pipeline.common.logging import configure_logging, get_logger

REFERENCE_DIR = Path(__file__).resolve().parents[2] / "data" / "reference"

configure_logging()
logger = get_logger(__name__)


def charger_pays(session) -> None:
    with (REFERENCE_DIR / "pays.csv").open(encoding="utf-8") as f:
        for ligne in csv.DictReader(f):
            if session.query(Emetteur).filter_by(code_pays=ligne["code_pays"]).first():
                continue
            session.add(
                Emetteur(
                    code_pays=ligne["code_pays"],
                    nom=ligne["nom"],
                    nom_normalise=ligne["nom_normalise"],
                )
            )
    session.commit()


def main() -> None:
    logger.info("creation_tables")
    Base.metadata.create_all(engine)

    with SessionLocal() as session:
        logger.info("chargement_referentiel_pays")
        charger_pays(session)

    logger.info("init_db_termine")


if __name__ == "__main__":
    main()
