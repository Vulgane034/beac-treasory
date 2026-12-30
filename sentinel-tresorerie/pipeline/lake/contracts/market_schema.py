"""Contrats Silver — `market_observation` et `market_auction` (ticket T9).

Données publiques RÉELLES : chaque ligne porte sa source, son lien et sa date de relevé.
Référence : docs/data-contracts/market_data.md, ADR 0005.
"""

from __future__ import annotations

import pandera.pandas as pa

from pipeline.lake.contracts.checks import (
    is_false,
    is_https_url,
    is_non_negative_decimal,
    is_positive_decimal,
    is_positive_int,
)

_REQUIRED_TEXT = pa.Check.str_length(min_value=1)
_PROVENANCE = {
    "source_name": pa.Column(str, checks=_REQUIRED_TEXT, nullable=False),
    "source_url": pa.Column(checks=pa.Check(is_https_url, element_wise=False), nullable=False),
    "retrieved_on": pa.Column("datetime64[ns]", nullable=False),
    "is_synthetic": pa.Column(checks=pa.Check(is_false, element_wise=False), nullable=False),
}


def _optional_amount() -> pa.Column:
    return pa.Column(checks=pa.Check(is_non_negative_decimal, element_wise=False), nullable=True)


MarketObservationSilverSchemaV1 = pa.DataFrameSchema(
    name="MarketObservationSilverSchemaV1",
    columns={
        "observation_id": pa.Column(str, unique=True, nullable=False),
        "series": pa.Column(
            str,
            checks=pa.Check.isin(
                [
                    "yield_curve",
                    "money_rate",
                    "primary_rate",
                    "primary_coverage",
                    "outstanding",
                    "holder_share",
                    "secondary_volume",
                ]
            ),
            nullable=False,
        ),
        "country": pa.Column(str, checks=_REQUIRED_TEXT, nullable=False),
        "item": pa.Column(str, checks=_REQUIRED_TEXT, nullable=False),
        "rank": pa.Column(checks=pa.Check(is_positive_int, element_wise=False), nullable=False),
        "tenor_days": pa.Column(
            checks=pa.Check(is_positive_int, element_wise=False), nullable=True
        ),
        "period_end": pa.Column("datetime64[ns]", nullable=False),
        "value": pa.Column(
            checks=pa.Check(is_non_negative_decimal, element_wise=False), nullable=False
        ),
        "unit": pa.Column(str, checks=pa.Check.isin(["pct", "md_fcfa"]), nullable=False),
        **_PROVENANCE,
    },
    strict=False,
    coerce=False,
)

MarketAuctionSilverSchemaV1 = pa.DataFrameSchema(
    name="MarketAuctionSilverSchemaV1",
    columns={
        "auction_id": pa.Column(str, unique=True, nullable=False),
        "country": pa.Column(str, checks=_REQUIRED_TEXT, nullable=False),
        "auction_date": pa.Column("datetime64[ns]", nullable=False),
        "instrument_type": pa.Column(str, checks=pa.Check.isin(["BTA", "OTA"]), nullable=False),
        "tenor_label": pa.Column(str, checks=_REQUIRED_TEXT, nullable=False),
        "amount_sought": pa.Column(
            checks=pa.Check(is_positive_decimal, element_wise=False), nullable=False
        ),
        "amount_bid": _optional_amount(),
        "amount_awarded": _optional_amount(),
        "avg_rate_pct": _optional_amount(),
        "avg_yield_pct": _optional_amount(),
        **_PROVENANCE,
    },
    strict=False,
    coerce=False,
)

OBSERVATION_IDENTITY = "observation_id"
AUCTION_IDENTITY = "auction_id"
