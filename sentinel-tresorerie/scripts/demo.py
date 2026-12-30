"""Lance la démonstration sur un poste, sans Docker ni PostgreSQL.

    cd frontend && npm ci && npm run build && cd ..
    python -m scripts.demo          puis ouvrir http://localhost:8000

Le jeu synthétique versionné traverse le vrai pipeline Bronze -> Silver -> Gold vers une
base SQLite temporaire, puis la vraie API et le cockpit construit sont servis ensemble.
Réservé à la démonstration : PostgreSQL reste la base de référence du projet.
"""

import argparse
import sqlite3
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.types import Scope

import pipeline.lake.gold_models  # noqa: F401 — enregistre les tables gold.*
import pipeline.lake.silver_models  # noqa: F401 — enregistre les tables silver.*
from backend.app.core.database import get_session
from backend.app.main import create_app
from pipeline.lake.models import LakeBase
from pipeline.lake.run_batch import DEFAULT_SOURCE, run_batch

DIST_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"


class SinglePageFiles(StaticFiles):
    """Rend index.html pour les adresses gérées par le cockpit (/placements, /fiches...)."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404 or path.startswith("api"):
                raise
            return await super().get_response("index.html", scope)


def build_demo_app(work_dir: Path, dist_dir: Path = DIST_DIR) -> FastAPI:
    engine = create_engine(f"sqlite:///{(work_dir / 'main.db').as_posix()}")

    @event.listens_for(engine, "connect")
    def _attach_schemas(connection: sqlite3.Connection, _record: object) -> None:
        for schema in ("lake", "silver", "gold"):
            connection.execute(
                f"ATTACH DATABASE ? AS {schema}", ((work_dir / f"{schema}.db").as_posix(),)
            )

    LakeBase.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    with factory() as session:
        run_batch(DEFAULT_SOURCE, session=session, lake_root=work_dir / "bronze")

    def _demo_session() -> Iterator[Session]:
        with factory() as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_session] = _demo_session
    app.mount("/", SinglePageFiles(directory=dist_dir, html=True))
    return app


def main() -> int:
    parser = argparse.ArgumentParser(description="Démonstration locale sur données synthétiques")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if not (DIST_DIR / "index.html").is_file():
        print("Cockpit absent : lancer « npm ci » puis « npm run build » dans frontend/.")
        return 1
    # ignore_cleanup_errors : sous Windows, SQLite peut encore tenir ses fichiers à l'arrêt.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work_dir:
        app = build_demo_app(Path(work_dir))
        print(f"Démonstration prête : http://localhost:{args.port} (Ctrl+C pour arrêter)")
        uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
