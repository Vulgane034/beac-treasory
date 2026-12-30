"""Catalogue des datasets autorisés dans le datalake (ADR 0002).

Source de vérité EXÉCUTABLE pour les contrôles d'ingestion. Le catalogue
documentaire lisible par un humain est `docs/data-catalog.md` — toute entrée
ajoutée ici doit y être répercutée (et inversement), cf. règle de
gouvernance : « toute nouvelle source doit apparaître au catalogue avant toute
ingestion en bronze ».
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DatasetCatalogEntry:
    name: str
    contract_doc: str  # chemin vers docs/data-contracts/<dataset>.md
    classification: str  # "synthetique" | "publique" | "interne" | "confidentiel"


CATALOG: dict[str, DatasetCatalogEntry] = {
    "treasury_entity": DatasetCatalogEntry(
        name="treasury_entity",
        contract_doc="docs/data-contracts/treasury_entity.md",
        classification="synthetique",
    ),
    "treasury_cash_flow": DatasetCatalogEntry(
        name="treasury_cash_flow",
        contract_doc="docs/data-contracts/treasury_cash_flow.md",
        classification="synthetique",
    ),
    "treasury_cash_position": DatasetCatalogEntry(
        name="treasury_cash_position",
        contract_doc="docs/data-contracts/treasury_cash_position.md",
        classification="synthetique",
    ),
    "treasury_instrument_catalog": DatasetCatalogEntry(
        name="treasury_instrument_catalog",
        contract_doc="docs/data-contracts/treasury_instrument_catalog.md",
        classification="synthetique",
    ),
    "treasury_counterparty": DatasetCatalogEntry(
        name="treasury_counterparty",
        contract_doc="docs/data-contracts/treasury_exposure.md",
        classification="synthetique",
    ),
    "treasury_exposure": DatasetCatalogEntry(
        name="treasury_exposure",
        contract_doc="docs/data-contracts/treasury_exposure.md",
        classification="synthetique",
    ),
    "treasury_regulatory_balance": DatasetCatalogEntry(
        name="treasury_regulatory_balance",
        contract_doc="docs/data-contracts/treasury_regulatory_balance.md",
        classification="synthetique",
    ),
    "market_observation": DatasetCatalogEntry(
        name="market_observation",
        contract_doc="docs/data-contracts/market_data.md",
        classification="publique",
    ),
    "market_auction": DatasetCatalogEntry(
        name="market_auction",
        contract_doc="docs/data-contracts/market_data.md",
        classification="publique",
    ),
}


class UnknownDatasetError(ValueError):
    """Levée quand un dataset n'est pas référencé dans le catalogue."""


def require_known_dataset(dataset: str) -> DatasetCatalogEntry:
    """Refuse explicitement toute ingestion d'un dataset non catalogué."""
    try:
        return CATALOG[dataset]
    except KeyError as exc:
        raise UnknownDatasetError(
            f"Dataset '{dataset}' absent du catalogue (docs/data-catalog.md) — "
            "ingestion refusée. Ajouter le dataset au catalogue avant toute "
            "collecte, conformément à la règle de gouvernance (ADR 0002)."
        ) from exc
