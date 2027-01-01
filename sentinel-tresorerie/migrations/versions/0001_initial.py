"""Schema initial : emetteur, document_source, calendrier_emission, adjudication,
courbe_rendement, politique_monetaire, programme_annuel, evenement, prevision.

Revision ID: 0001
Revises:
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ENUM, JSONB

revision: str = "0001"
down_revision: str | None = None
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

# create_type=False : les types sont créés explicitement dans upgrade() ; sans cela,
# op.create_table les recrée et PostgreSQL échoue (DuplicateObject).
statut_donnee = ENUM(
    "officielle", "non_officielle", "reconstruite", name="statut_donnee", create_type=False
)
niveau_alerte = ENUM("info", "attention", "critique", name="niveau_alerte", create_type=False)
source_document = ENUM(
    "beac", "tresor_national", "presse", "manuel", name="source_document", create_type=False
)
methode_extraction = ENUM("regex", "llm", "manuel", name="methode_extraction", create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    for enum_type in (statut_donnee, niveau_alerte, source_document, methode_extraction):
        enum_type.create(bind, checkfirst=True)

    op.create_table(
        "emetteur",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("code_pays", sa.CHAR(2), nullable=False, unique=True),
        sa.Column("nom", sa.String(100), nullable=False),
        sa.Column("nom_normalise", sa.String(100), nullable=False),
    )

    op.create_table(
        "document_source",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("url", sa.Text),
        sa.Column("chemin_fichier", sa.Text, nullable=False),
        sa.Column("md5", sa.CHAR(32), nullable=False, unique=True),
        sa.Column("date_collecte", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("type_document", sa.String(50), nullable=False),
        sa.Column("source", source_document, nullable=False),
        sa.Column("metadonnees", JSONB),
    )

    op.create_table(
        "calendrier_emission",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("emetteur_id", sa.Integer, sa.ForeignKey("emetteur.id"), nullable=False),
        sa.Column("annee", sa.Integer, nullable=False),
        sa.Column("trimestre", sa.SmallInteger, nullable=False),
        sa.Column("instrument", sa.String(10), nullable=False),
        sa.Column("maturite_jours", sa.Integer, nullable=False),
        sa.Column("date_prevue", sa.Date),
        sa.Column("montant_prevu", sa.Numeric(18, 2)),
        sa.Column("document_source_id", sa.Integer, sa.ForeignKey("document_source.id")),
        sa.CheckConstraint("trimestre BETWEEN 1 AND 4", name="ck_calendrier_trimestre"),
    )

    op.create_table(
        "adjudication",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("emetteur_id", sa.Integer, sa.ForeignKey("emetteur.id"), nullable=False),
        sa.Column("instrument", sa.String(10), nullable=False),
        sa.Column("maturite_jours", sa.Integer, nullable=False),
        sa.Column("date_adjudication", sa.Date, nullable=False),
        sa.Column("date_reglement", sa.Date),
        sa.Column("date_echeance", sa.Date),
        sa.Column("montant_annonce", sa.Numeric(18, 2)),
        sa.Column("total_offres", sa.Numeric(18, 2)),
        sa.Column("montant_servi", sa.Numeric(18, 2)),
        sa.Column("taux_moyen_pondere", sa.Numeric(6, 3)),
        sa.Column("taux_marginal", sa.Numeric(6, 3)),
        sa.Column("taux_souscription", sa.Numeric(6, 3)),
        sa.Column("statut", statut_donnee, nullable=False, server_default="officielle"),
        sa.Column("confidence_score", sa.Numeric(4, 3)),
        sa.Column("extraction_method", methode_extraction),
        sa.Column("document_source_annonce_id", sa.Integer, sa.ForeignKey("document_source.id")),
        sa.Column("document_source_resultat_id", sa.Integer, sa.ForeignKey("document_source.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint(
            "emetteur_id",
            "instrument",
            "maturite_jours",
            "date_adjudication",
            name="adjudication_unique_evenement",
        ),
        sa.CheckConstraint(
            "date_reglement IS NULL OR date_reglement >= date_adjudication",
            name="ck_adjudication_reglement",
        ),
        sa.CheckConstraint(
            "date_echeance IS NULL OR date_echeance > date_adjudication",
            name="ck_adjudication_echeance",
        ),
        sa.CheckConstraint(
            "montant_servi IS NULL OR total_offres IS NULL OR montant_servi <= total_offres",
            name="ck_adjudication_montant_servi",
        ),
        sa.CheckConstraint(
            "taux_marginal IS NULL OR taux_moyen_pondere IS NULL "
            "OR taux_marginal >= taux_moyen_pondere",
            name="ck_adjudication_taux_marginal",
        ),
    )
    op.create_index(
        "idx_adjudication_emetteur_date", "adjudication", ["emetteur_id", "date_adjudication"]
    )

    op.create_table(
        "courbe_rendement",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("emetteur_id", sa.Integer, sa.ForeignKey("emetteur.id"), nullable=False),
        sa.Column("mois", sa.Date, nullable=False),
        sa.Column("maturite_jours", sa.Integer, nullable=False),
        sa.Column("rendement", sa.Numeric(6, 3), nullable=False),
        sa.Column("statut", statut_donnee, nullable=False, server_default="officielle"),
        sa.Column("document_source_id", sa.Integer, sa.ForeignKey("document_source.id")),
        sa.UniqueConstraint("emetteur_id", "mois", "maturite_jours"),
    )
    op.create_index("idx_courbe_emetteur_mois", "courbe_rendement", ["emetteur_id", "mois"])

    op.create_table(
        "politique_monetaire",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("date_decision", sa.Date, nullable=False, unique=True),
        sa.Column("tiao", sa.Numeric(5, 3), nullable=False),
        sa.Column("document_source_id", sa.Integer, sa.ForeignKey("document_source.id")),
    )

    op.create_table(
        "programme_annuel",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("emetteur_id", sa.Integer, sa.ForeignKey("emetteur.id"), nullable=False),
        sa.Column("annee", sa.Integer, nullable=False),
        sa.Column("montant_prevu_total", sa.Numeric(18, 2)),
        sa.Column("document_source_id", sa.Integer, sa.ForeignKey("document_source.id")),
        sa.UniqueConstraint("emetteur_id", "annee"),
    )

    op.create_table(
        "evenement",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("emetteur_id", sa.Integer, sa.ForeignKey("emetteur.id")),
        sa.Column("date_evenement", sa.Date, nullable=False),
        sa.Column("type_evenement", sa.String(50), nullable=False),
        sa.Column("niveau", niveau_alerte, nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("document_source_id", sa.Integer, sa.ForeignKey("document_source.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("idx_evenement_date", "evenement", ["date_evenement"])

    op.create_table(
        "prevision",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("adjudication_id", sa.Integer, sa.ForeignKey("adjudication.id"), nullable=False),
        sa.Column("taux_prevu", sa.Numeric(6, 3), nullable=False),
        sa.Column("borne_basse", sa.Numeric(6, 3)),
        sa.Column("borne_haute", sa.Numeric(6, 3)),
        sa.Column("version_modele", sa.String(20), nullable=False),
        sa.Column("facteurs", JSONB),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("prevision")
    op.drop_table("evenement")
    op.drop_table("programme_annuel")
    op.drop_table("politique_monetaire")
    op.drop_table("courbe_rendement")
    op.drop_table("adjudication")
    op.drop_table("calendrier_emission")
    op.drop_table("document_source")
    op.drop_table("emetteur")

    bind = op.get_bind()
    for enum_type in (methode_extraction, source_document, niveau_alerte, statut_donnee):
        enum_type.drop(bind, checkfirst=True)
