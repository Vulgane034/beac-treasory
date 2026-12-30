"""Lecture des données publiques de marché en gold (docs/data-contracts/market_data.md)."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy import Boolean, Column, Date, Integer, Numeric, String, Table, select
from sqlalchemy.orm import Session

from backend.app.data_hub.repository import metadata

market_observation_table = Table(
    "market_observation",
    metadata,
    Column("observation_id", String, primary_key=True),
    Column("series", String),
    Column("country", String),
    Column("item", String),
    Column("rank", Integer),
    Column("tenor_days", Integer),
    Column("period_end", Date),
    Column("value", Numeric(18, 4)),
    Column("unit", String),
    Column("source_name", String),
    Column("source_url", String),
    Column("retrieved_on", Date),
    Column("is_synthetic", Boolean),
)
market_auction_table = Table(
    "market_auction",
    metadata,
    Column("auction_id", String, primary_key=True),
    Column("country", String),
    Column("auction_date", Date),
    Column("instrument_type", String),
    Column("tenor_label", String),
    Column("amount_sought", Numeric(18, 2)),
    Column("amount_bid", Numeric(18, 2)),
    Column("amount_awarded", Numeric(18, 2)),
    Column("avg_rate_pct", Numeric(9, 4)),
    Column("avg_yield_pct", Numeric(9, 4)),
    Column("source_name", String),
    Column("source_url", String),
    Column("retrieved_on", Date),
    Column("is_synthetic", Boolean),
)

Series = Literal[
    "yield_curve",
    "money_rate",
    "primary_rate",
    "primary_coverage",
    "outstanding",
    "holder_share",
    "secondary_volume",
]


class _Sourced(BaseModel):
    """Une donnée réelle ne circule jamais sans sa source."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    source_name: str
    source_url: str
    retrieved_on: date
    is_synthetic: Literal[False]


class MarketObservation(_Sourced):
    series: Series
    country: str
    item: str
    rank: int
    tenor_days: int | None
    period_end: date
    value: Decimal
    unit: Literal["pct", "md_fcfa"]


class MarketAuction(_Sourced):
    auction_id: str
    country: str
    auction_date: date
    instrument_type: Literal["BTA", "OTA"]
    tenor_label: str
    amount_sought: Decimal
    amount_bid: Decimal | None
    amount_awarded: Decimal | None
    avg_rate_pct: Decimal | None
    avg_yield_pct: Decimal | None


def load_market_observations(session: Session) -> list[MarketObservation]:
    table = market_observation_table
    rows = session.execute(
        select(table).order_by(table.c.series, table.c.rank, table.c.country, table.c.period_end)
    )
    return [MarketObservation.model_validate(row) for row in rows]


def load_market_auctions(session: Session) -> list[MarketAuction]:
    table = market_auction_table
    rows = session.execute(
        select(table).order_by(table.c.auction_date.desc(), table.c.auction_id.desc())
    )
    return [MarketAuction.model_validate(row) for row in rows]
