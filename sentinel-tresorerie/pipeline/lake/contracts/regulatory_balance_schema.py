"""Contrat Silver — `treasury_regulatory_balance` (ticket T10, ADR 0006). Jeu fictif.

Postes de bilan dont une banque a besoin pour calculer ses normes COBAC et BEAC.
"""

from __future__ import annotations

from decimal import Decimal

import pandas as pd
import pandera.pandas as pa

from pipeline.lake.contracts.checks import is_non_negative_decimal, is_positive_decimal, is_true

# Dénominateurs d'une norme : zéro rendrait le ratio impossible à calculer.
_POSITIVE = ("net_own_funds", "risk_weighted_assets", "sight_deposits", "long_term_uses")
_NON_NEGATIVE = (
    "savings_deposits",
    "term_deposits",
    "term_deposits_under_1m",
    "central_bank_drawing_rights",
    "customer_loans_due_under_1m",
    "customer_debit_accounts",
    "off_balance_commitments",
    "long_term_resources",
    "reserve_average_balance",
)


def _short_term_within_term(df: pd.DataFrame) -> pd.Series:
    return pd.Series(
        [
            not (isinstance(short, Decimal) and isinstance(total, Decimal)) or short <= total
            for short, total in zip(df["term_deposits_under_1m"], df["term_deposits"], strict=True)
        ],
        index=df.index,
        dtype=bool,
    )


RegulatoryBalanceSilverSchemaV1 = pa.DataFrameSchema(
    name="RegulatoryBalanceSilverSchemaV1",
    columns={
        "balance_id": pa.Column(str, unique=True, nullable=False),
        "entity_id": pa.Column(str, checks=pa.Check.str_length(min_value=1), nullable=False),
        "as_of_date": pa.Column("datetime64[ns]", nullable=False),
        **{
            name: pa.Column(
                checks=pa.Check(is_positive_decimal, element_wise=False), nullable=False
            )
            for name in _POSITIVE
        },
        **{
            name: pa.Column(
                checks=pa.Check(is_non_negative_decimal, element_wise=False), nullable=False
            )
            for name in _NON_NEGATIVE
        },
        "is_synthetic": pa.Column(checks=pa.Check(is_true, element_wise=False), nullable=False),
    },
    checks=pa.Check(
        _short_term_within_term,
        element_wise=False,
        error="term_deposits_under_1m doit être <= term_deposits",
    ),
    strict=False,
    coerce=False,
)

IDENTITY_COLUMN = "balance_id"
