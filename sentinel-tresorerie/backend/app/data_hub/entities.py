"""Entités lues depuis gold (docs/data-dictionary.md). Montants en FCFA, taux en %."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict


class _Entity(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    is_synthetic: bool


class GroupEntity(_Entity):
    """Banque ou filiale du groupe."""

    entity_id: str
    entity_name: str
    country: str


class CashPosition(_Entity):
    position_id: str
    entity_id: str
    as_of_date: date
    currency: Literal["XAF"]
    available_liquidity: Decimal
    mobilizable_liquidity: Decimal
    source_dataset: str


class CashFlow(_Entity):
    flow_id: str
    flow_date: date
    direction: Literal["inflow", "outflow"]
    amount: Decimal
    currency: Literal["XAF"]
    category: str
    certainty: Literal["contractual", "behavioral"]
    source_dataset: str


class Instrument(_Entity):
    instrument_id: str
    instrument_type: Literal["BTA", "OTA"]
    issuer_country: str
    nominal_unit: Decimal
    tenor_days: int
    rate_pct: Decimal
    price_pct: Decimal | None
    issue_date: date
    maturity_date: date
    day_count_convention: str
    fee_bps: Decimal
