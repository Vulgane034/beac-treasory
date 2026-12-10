"""Connexion a la base PostgreSQL."""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg2://sentinel:sentinel@localhost:5432/sentinel_tresorerie",
)

engine = create_engine(DATABASE_URL, future=True)
SessionLocal: sessionmaker[Session] = sessionmaker(bind=engine, future=True)
