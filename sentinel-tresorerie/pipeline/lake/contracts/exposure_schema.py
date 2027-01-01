"""Contrats Silver — `treasury_counterparty` et `treasury_exposure` (tickets T9, T10).

Référence : docs/data-contracts/treasury_exposure.md, ADR 0005 et 0006. Jeux fictifs uniquement.
"""

from __future__ import annotations

from decimal import Decimal

import pandas as pd
import pandera.pandas as pa

from pipeline.lake.contracts.checks import (
    is_non_negative_decimal,
    is_non_negative_int,
    is_positive_decimal,
    is_true,
)

_REQUIRED_TEXT = pa.Check.str_length(min_value=1)


def _provision_within_amount(df: pd.DataFrame) -> pd.Series:
    return pd.Series(
        [
            not (isinstance(provision, Decimal) and isinstance(amount, Decimal))
            or provision <= amount
            for provision, amount in zip(df["provision_amount"], df["amount"], strict=True)
        ],
        index=df.index,
        dtype=bool,
    )


CounterpartySilverSchemaV1 = pa.DataFrameSchema(
    name="CounterpartySilverSchemaV1",
    columns={
        "counterparty_id": pa.Column(str, unique=True, nullable=False),
        "counterparty_name": pa.Column(str, checks=_REQUIRED_TEXT, nullable=False),
        "counterparty_type": pa.Column(
            str, checks=pa.Check.isin(["sovereign", "bank", "corporate", "retail"]), nullable=False
        ),
        "country": pa.Column(str, checks=_REQUIRED_TEXT, nullable=False),
        "is_synthetic": pa.Column(checks=pa.Check(is_true, element_wise=False), nullable=False),
    },
    strict=False,
    coerce=False,
)

ExposureSilverSchemaV1 = pa.DataFrameSchema(
    name="ExposureSilverSchemaV1",
    columns={
        "exposure_id": pa.Column(str, unique=True, nullable=False),
        "entity_id": pa.Column(str, checks=_REQUIRED_TEXT, nullable=False),
        "counterparty_id": pa.Column(str, checks=_REQUIRED_TEXT, nullable=False),
        "as_of_date": pa.Column("datetime64[ns]", nullable=False),
        "product": pa.Column(
            str,
            checks=pa.Check.isin(["government_security", "interbank_loan", "customer_loan"]),
            nullable=False,
        ),
        "amount": pa.Column(
            checks=pa.Check(is_positive_decimal, element_wise=False), nullable=False
        ),
        "days_past_due": pa.Column(
            checks=pa.Check(is_non_negative_int, element_wise=False), nullable=False
        ),
        "provision_amount": pa.Column(
            checks=pa.Check(is_non_negative_decimal, element_wise=False), nullable=False
        ),
        "guarantee": pa.Column(
            str, checks=pa.Check.isin(["none", "types_1_2", "types_3_5"]), nullable=False
        ),
        "is_synthetic": pa.Column(checks=pa.Check(is_true, element_wise=False), nullable=False),
    },
    checks=pa.Check(
        _provision_within_amount,
        element_wise=False,
        error="provision_amount doit être <= amount",
    ),
    strict=False,
    coerce=False,
)

COUNTERPARTY_IDENTITY = "counterparty_id"
EXPOSURE_IDENTITY = "exposure_id"
