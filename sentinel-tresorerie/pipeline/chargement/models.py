"""Modeles SQLAlchemy miroir de schema.sql."""

from __future__ import annotations

import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class StatutDonnee(str, enum.Enum):
    officielle = "officielle"
    non_officielle = "non_officielle"
    reconstruite = "reconstruite"


class NiveauAlerte(str, enum.Enum):
    info = "info"
    attention = "attention"
    critique = "critique"


class SourceDocument(str, enum.Enum):
    beac = "beac"
    tresor_national = "tresor_national"
    presse = "presse"
    manuel = "manuel"


class MethodeExtraction(str, enum.Enum):
    regex = "regex"
    llm = "llm"
    manuel = "manuel"


class Emetteur(Base):
    __tablename__ = "emetteur"

    id: Mapped[int] = mapped_column(primary_key=True)
    code_pays: Mapped[str] = mapped_column(String(2), unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String(100), nullable=False)
    nom_normalise: Mapped[str] = mapped_column(String(100), nullable=False)


class DocumentSource(Base):
    __tablename__ = "document_source"

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str | None] = mapped_column(String)
    chemin_fichier: Mapped[str] = mapped_column(String, nullable=False)
    md5: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    date_collecte: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    type_document: Mapped[str] = mapped_column(String(50), nullable=False)
    source: Mapped[SourceDocument] = mapped_column(nullable=False)
    metadonnees: Mapped[dict | None] = mapped_column(JSONB)


class CalendrierEmission(Base):
    __tablename__ = "calendrier_emission"

    id: Mapped[int] = mapped_column(primary_key=True)
    emetteur_id: Mapped[int] = mapped_column(ForeignKey("emetteur.id"), nullable=False)
    annee: Mapped[int] = mapped_column(nullable=False)
    trimestre: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    instrument: Mapped[str] = mapped_column(String(10), nullable=False)
    maturite_jours: Mapped[int] = mapped_column(nullable=False)
    date_prevue: Mapped[date | None] = mapped_column(Date)
    montant_prevu: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    document_source_id: Mapped[int | None] = mapped_column(ForeignKey("document_source.id"))

    __table_args__ = (CheckConstraint("trimestre BETWEEN 1 AND 4"),)


class Adjudication(Base):
    __tablename__ = "adjudication"

    id: Mapped[int] = mapped_column(primary_key=True)
    emetteur_id: Mapped[int] = mapped_column(ForeignKey("emetteur.id"), nullable=False)
    instrument: Mapped[str] = mapped_column(String(10), nullable=False)
    maturite_jours: Mapped[int] = mapped_column(nullable=False)
    date_adjudication: Mapped[date] = mapped_column(Date, nullable=False)
    date_reglement: Mapped[date | None] = mapped_column(Date)
    date_echeance: Mapped[date | None] = mapped_column(Date)
    montant_annonce: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    total_offres: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    montant_servi: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    taux_moyen_pondere: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    taux_marginal: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    taux_souscription: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    statut: Mapped[StatutDonnee] = mapped_column(default=StatutDonnee.officielle)
    confidence_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    extraction_method: Mapped[MethodeExtraction | None] = mapped_column()
    document_source_annonce_id: Mapped[int | None] = mapped_column(ForeignKey("document_source.id"))
    document_source_resultat_id: Mapped[int | None] = mapped_column(
        ForeignKey("document_source.id")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    previsions: Mapped[list[Prevision]] = relationship(back_populates="adjudication")

    __table_args__ = (
        UniqueConstraint("emetteur_id", "instrument", "maturite_jours", "date_adjudication"),
        CheckConstraint("date_reglement IS NULL OR date_reglement >= date_adjudication"),
        CheckConstraint("date_echeance IS NULL OR date_echeance > date_adjudication"),
        CheckConstraint(
            "montant_servi IS NULL OR total_offres IS NULL OR montant_servi <= total_offres"
        ),
        CheckConstraint(
            "taux_marginal IS NULL OR taux_moyen_pondere IS NULL "
            "OR taux_marginal >= taux_moyen_pondere"
        ),
    )


class CourbeRendement(Base):
    __tablename__ = "courbe_rendement"

    id: Mapped[int] = mapped_column(primary_key=True)
    emetteur_id: Mapped[int] = mapped_column(ForeignKey("emetteur.id"), nullable=False)
    mois: Mapped[date] = mapped_column(Date, nullable=False)
    maturite_jours: Mapped[int] = mapped_column(nullable=False)
    rendement: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False)
    statut: Mapped[StatutDonnee] = mapped_column(default=StatutDonnee.officielle)
    document_source_id: Mapped[int | None] = mapped_column(ForeignKey("document_source.id"))

    __table_args__ = (UniqueConstraint("emetteur_id", "mois", "maturite_jours"),)


class PolitiqueMonetaire(Base):
    __tablename__ = "politique_monetaire"

    id: Mapped[int] = mapped_column(primary_key=True)
    date_decision: Mapped[date] = mapped_column(Date, unique=True, nullable=False)
    tiao: Mapped[Decimal] = mapped_column(Numeric(5, 3), nullable=False)
    document_source_id: Mapped[int | None] = mapped_column(ForeignKey("document_source.id"))


class ProgrammeAnnuel(Base):
    __tablename__ = "programme_annuel"

    id: Mapped[int] = mapped_column(primary_key=True)
    emetteur_id: Mapped[int] = mapped_column(ForeignKey("emetteur.id"), nullable=False)
    annee: Mapped[int] = mapped_column(nullable=False)
    montant_prevu_total: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    document_source_id: Mapped[int | None] = mapped_column(ForeignKey("document_source.id"))

    __table_args__ = (UniqueConstraint("emetteur_id", "annee"),)


class Evenement(Base):
    __tablename__ = "evenement"

    id: Mapped[int] = mapped_column(primary_key=True)
    emetteur_id: Mapped[int | None] = mapped_column(ForeignKey("emetteur.id"))
    date_evenement: Mapped[date] = mapped_column(Date, nullable=False)
    type_evenement: Mapped[str] = mapped_column(String(50), nullable=False)
    niveau: Mapped[NiveauAlerte] = mapped_column(nullable=False)
    description: Mapped[str] = mapped_column(nullable=False)
    document_source_id: Mapped[int | None] = mapped_column(ForeignKey("document_source.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Prevision(Base):
    __tablename__ = "prevision"

    id: Mapped[int] = mapped_column(primary_key=True)
    adjudication_id: Mapped[int] = mapped_column(ForeignKey("adjudication.id"), nullable=False)
    taux_prevu: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False)
    borne_basse: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    borne_haute: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    version_modele: Mapped[str] = mapped_column(String(20), nullable=False)
    facteurs: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    adjudication: Mapped[Adjudication] = relationship(back_populates="previsions")
