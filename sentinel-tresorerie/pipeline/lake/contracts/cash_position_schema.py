"""Contrat de donnée Silver — `treasury_cash_position` (ticket T1.2).

Référence : docs/data-contracts/treasury_cash_position.md, docs/data-governance.md §2.
"""

from __future__ import annotations

from decimal import Decimal

import pandas as pd
import pandera.pandas as pa

from pipeline.lake.contracts.checks import is_non_negative_decimal, is_true


def _mobilizable_within_available(df: pd.DataFrame) -> pd.Series:
    """Un montant absent est déjà rejeté par le contrôle de sa colonne : il est ignoré
    ici, car le comparer lèverait une erreur qui désactiverait la règle pour tout le lot."""
    return pd.Series(
        [
            not (isinstance(mobilizable, Decimal) and isinstance(available, Decimal))
            or mobilizable <= available
            for mobilizable, available in zip(
                df["mobilizable_liquidity"], df["available_liquidity"], strict=True
            )
        ],
        index=df.index,
        dtype=bool,
    )


CashPositionSilverSchemaV1 = pa.DataFrameSchema(
    name="CashPositionSilverSchemaV1",
    columns={
        "position_id": pa.Column(str, unique=True, nullable=False),
        "entity_id": pa.Column(str, checks=pa.Check.str_length(min_value=1), nullable=False),
        "as_of_date": pa.Column("datetime64[ns]", nullable=False),
        "currency": pa.Column(str, checks=pa.Check.equal_to("XAF"), nullable=False),
        "available_liquidity": pa.Column(
            checks=pa.Check(is_non_negative_decimal, element_wise=False), nullable=False
        ),
        "mobilizable_liquidity": pa.Column(
            checks=pa.Check(is_non_negative_decimal, element_wise=False), nullable=False
        ),
        "source_dataset": pa.Column(str, nullable=False),
        "is_synthetic": pa.Column(checks=pa.Check(is_true, element_wise=False), nullable=False),
    },
    checks=pa.Check(
        _mobilizable_within_available,
        element_wise=False,
        error="mobilizable_liquidity doit être <= available_liquidity",
    ),
    strict=False,
    coerce=False,
)

IDENTITY_COLUMN = "position_id"

__all__ = ["CashPositionSilverSchemaV1", "IDENTITY_COLUMN"]
