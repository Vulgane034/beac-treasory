"""Association dataset -> (schéma pandera, colonne d'identité) — ticket T1.2."""

from __future__ import annotations

from dataclasses import dataclass

import pandera.pandas as pa

from pipeline.lake.contracts.cash_flow_schema import IDENTITY_COLUMN as CASH_FLOW_IDENTITY
from pipeline.lake.contracts.cash_flow_schema import CashFlowSilverSchemaV1
from pipeline.lake.contracts.cash_position_schema import (
    IDENTITY_COLUMN as CASH_POSITION_IDENTITY,
)
from pipeline.lake.contracts.cash_position_schema import CashPositionSilverSchemaV1
from pipeline.lake.contracts.entity_schema import IDENTITY_COLUMN as ENTITY_IDENTITY
from pipeline.lake.contracts.entity_schema import EntitySilverSchemaV1
from pipeline.lake.contracts.exposure_schema import (
    COUNTERPARTY_IDENTITY,
    EXPOSURE_IDENTITY,
    CounterpartySilverSchemaV1,
    ExposureSilverSchemaV1,
)
from pipeline.lake.contracts.instrument_schema import IDENTITY_COLUMN as INSTRUMENT_IDENTITY
from pipeline.lake.contracts.instrument_schema import InstrumentSilverSchemaV1
from pipeline.lake.contracts.market_schema import (
    AUCTION_IDENTITY,
    OBSERVATION_IDENTITY,
    MarketAuctionSilverSchemaV1,
    MarketObservationSilverSchemaV1,
)
from pipeline.lake.contracts.regulatory_balance_schema import (
    IDENTITY_COLUMN as REGULATORY_BALANCE_IDENTITY,
)
from pipeline.lake.contracts.regulatory_balance_schema import (
    RegulatoryBalanceSilverSchemaV1,
)


@dataclass(frozen=True)
class SilverContractEntry:
    schema: pa.DataFrameSchema
    identity_column: str
    silver_table: str


SILVER_CONTRACTS: dict[str, SilverContractEntry] = {
    "treasury_entity": SilverContractEntry(
        schema=EntitySilverSchemaV1,
        identity_column=ENTITY_IDENTITY,
        silver_table="entity",
    ),
    "treasury_cash_flow": SilverContractEntry(
        schema=CashFlowSilverSchemaV1,
        identity_column=CASH_FLOW_IDENTITY,
        silver_table="cash_flow",
    ),
    "treasury_cash_position": SilverContractEntry(
        schema=CashPositionSilverSchemaV1,
        identity_column=CASH_POSITION_IDENTITY,
        silver_table="cash_position",
    ),
    "treasury_instrument_catalog": SilverContractEntry(
        schema=InstrumentSilverSchemaV1,
        identity_column=INSTRUMENT_IDENTITY,
        silver_table="instrument",
    ),
    "treasury_counterparty": SilverContractEntry(
        schema=CounterpartySilverSchemaV1,
        identity_column=COUNTERPARTY_IDENTITY,
        silver_table="counterparty",
    ),
    "treasury_exposure": SilverContractEntry(
        schema=ExposureSilverSchemaV1,
        identity_column=EXPOSURE_IDENTITY,
        silver_table="exposure",
    ),
    "treasury_regulatory_balance": SilverContractEntry(
        schema=RegulatoryBalanceSilverSchemaV1,
        identity_column=REGULATORY_BALANCE_IDENTITY,
        silver_table="regulatory_balance",
    ),
    "market_observation": SilverContractEntry(
        schema=MarketObservationSilverSchemaV1,
        identity_column=OBSERVATION_IDENTITY,
        silver_table="market_observation",
    ),
    "market_auction": SilverContractEntry(
        schema=MarketAuctionSilverSchemaV1,
        identity_column=AUCTION_IDENTITY,
        silver_table="market_auction",
    ),
}


def require_silver_contract(dataset: str) -> SilverContractEntry:
    try:
        return SILVER_CONTRACTS[dataset]
    except KeyError as exc:
        raise ValueError(
            f"Aucun contrat Silver pour le dataset '{dataset}' — "
            "pipeline.lake.contracts.registry.SILVER_CONTRACTS doit être étendu "
            "avant d'appeler conform_dataset."
        ) from exc
