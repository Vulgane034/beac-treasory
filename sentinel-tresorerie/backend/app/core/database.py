"""Session PostgreSQL de l'API, ouverte à la première requête qui en a besoin."""

from collections.abc import Iterator
from functools import lru_cache

from fastapi import Depends, HTTPException, status
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import Settings, get_settings


@lru_cache
def _session_factory(database_url: str) -> sessionmaker[Session]:
    return sessionmaker(bind=create_engine(database_url, pool_pre_ping=True))


def get_session(settings: Settings = Depends(get_settings)) -> Iterator[Session]:
    """Base injoignable ou tables absentes : 503 explicite, sans détail technique."""
    with _session_factory(settings.database_url)() as session:
        try:
            yield session
        except (OperationalError, ProgrammingError) as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Base de données indisponible ou jeu de données non chargé.",
            ) from exc
