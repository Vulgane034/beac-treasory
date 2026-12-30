"""Normes COBAC et BEAC appliquées par la plateforme (ADR 0006).

Seul endroit où un seuil réglementaire est écrit : les calculs, l'API et le cockpit le lisent
ici. `evidence` dit si le texte officiel a été lu, ou si le seuil vient d'une source qui le cite.
"""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

RuleCode = Literal[
    "LIQUIDITY_RATIO",
    "RESERVE_REQUIREMENT",
    "SINGLE_EXPOSURE",
    "LARGE_EXPOSURES",
    "TRANSFORMATION",
    "RISK_COVERAGE",
]


class Rule(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: RuleCode
    label: str
    authority: Literal["COBAC", "BEAC"]
    reference: str
    bound: Literal["min", "max"]
    threshold_pct: Decimal
    evidence: Literal["official", "secondary"]
    source_url: str


class OpenPoint(BaseModel):
    """Point que les sources consultées ne tranchent pas : à confirmer, jamais supposé réglé."""

    model_config = ConfigDict(frozen=True)

    topic: str
    text: str


REGULATION_VERSION = "cemac-2026-12-30"
_BEAC_SITE = "https://www.beac.int/wp-content/uploads"

RULES: tuple[Rule, ...] = (
    Rule(
        code="LIQUIDITY_RATIO",
        label="Liquidité à un mois",
        authority="COBAC",
        reference="R-93/06, art. 5",
        bound="min",
        threshold_pct=Decimal(100),
        evidence="official",
        source_url=f"{_BEAC_SITE}/2016/10/cbR-93_06.pdf",
    ),
    Rule(
        code="RESERVE_REQUIREMENT",
        label="Réserves obligatoires",
        authority="BEAC",
        reference="CPM du 14/12/2026",
        bound="min",
        threshold_pct=Decimal(100),
        evidence="official",
        source_url=(
            f"{_BEAC_SITE}/2018/11/"
            "Rapport-sur-La-Politique-Mon%C3%A9taire-de-la-BEAC_Sept-2026_vf_new2_Publiable.pdf"
        ),
    ),
    Rule(
        code="SINGLE_EXPOSURE",
        label="Plus gros client / fonds propres",
        authority="COBAC",
        reference="R-2020/01, art. 1",
        bound="max",
        threshold_pct=Decimal(25),
        evidence="secondary",
        source_url="https://basereglementaire.com/article-1-cobac-r-2020-01/",
    ),
    Rule(
        code="LARGE_EXPOSURES",
        label="Grands risques / fonds propres",
        authority="COBAC",
        reference="R-2020/01, art. 1",
        bound="max",
        threshold_pct=Decimal(800),
        evidence="secondary",
        source_url=(
            "https://droitmediasfinance.com/index.php/actualites/droit-bancaire/"
            "287-cemac-cobac-ce-qui-change-pour-la-division-des-risques-bancaires"
        ),
    ),
    Rule(
        code="TRANSFORMATION",
        label="Ressources / emplois longs",
        authority="COBAC",
        reference="R-93/07, art. 4",
        bound="min",
        threshold_pct=Decimal(50),
        evidence="official",
        source_url=f"{_BEAC_SITE}/2016/10/cbR-93_07.pdf",
    ),
    Rule(
        code="RISK_COVERAGE",
        label="Fonds propres / risques",
        authority="COBAC",
        reference="rapport annuel 2024",
        bound="min",
        threshold_pct=Decimal("10.5"),
        evidence="official",
        source_url=(
            f"{_BEAC_SITE}/2016/10/Rapport-annuel-de-la-COBAC-2024-PDF-14.8-Mo_compressed-1.pdf"
        ),
    ),
)
RULE_BY_CODE: dict[RuleCode, Rule] = {rule.code: rule for rule in RULES}

LARGE_EXPOSURE_PCT = Decimal(10)
"""Un client est un « grand risque » au-delà de 10 % des fonds propres nets (depuis 2023)."""

RESERVE_SIGHT_PCT = Decimal("6.50")
RESERVE_TERM_PCT = Decimal("4.00")

DOUBTFUL_AFTER_DAYS = 90
"""R-2018/01, art. 8 et 9 : impayée jusqu'à 90 jours, douteuse au-delà (hors immobilier)."""

PROVISION_SCHEDULES: dict[str, tuple[Decimal, ...]] = {
    # R-2018/01, art. 18 : taux cumulé minimal à la 1re, 2e, 3e clôture après le déclassement.
    "none": (Decimal(50), Decimal(100)),
    "types_1_2": (Decimal(0),),
    "types_3_5": (Decimal(25), Decimal(75), Decimal(100)),
}

OPEN_POINTS: tuple[OpenPoint, ...] = (
    OpenPoint(
        topic="Prêts aux États et limite de 25 %",
        text=(
            "Les textes lus ne disent pas comment un État compte dans cette limite. "
            "La page Contreparties montre leur part des fonds propres, sans verdict."
        ),
    ),
    OpenPoint(
        topic="Pondération des États",
        text=(
            "Dernière circulaire trouvée, octobre 2024 : de 80 à 100 % selon l'État, puis 0 % "
            "pour le Cameroun en 2025. Rien trouvé pour 2026."
        ),
    ),
    OpenPoint(
        topic="Division des risques",
        text=(
            "Seuils de 25 %, 10 % et 800 % repris de sites juridiques et de rapports : le texte "
            "officiel n'a pas pu être ouvert. Montants comptés sans pondération, par prudence."
        ),
    ),
    OpenPoint(
        topic="Assiette des réserves obligatoires",
        text="L'épargne est comptée avec les dépôts à vue : à vérifier avec l'instruction BEAC.",
    ),
    OpenPoint(
        topic="Crédits immobiliers",
        text="Ils deviennent douteux après 180 jours, et non 90. Le jeu fictif n'en contient pas.",
    ),
)
