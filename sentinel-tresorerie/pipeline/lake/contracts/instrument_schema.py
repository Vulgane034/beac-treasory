"""Contrat de donnée Silver — `treasury_instrument_catalog` (ticket T1.2).

Référence : docs/data-contracts/treasury_instrument_catalog.md,
docs/data-governance.md §2. `day_count_convention` n'est volontairement PAS
restreinte à "ACT/360" (BTA) ou "ACT/ACT" (OTA) par ce schéma : HYPOTHESE_DEMO
(cf. backlog T2b, AGENTS.md règle 1), pas une règle de qualité à faire respecter
par construction — seule sa présence (non vide) est exigée ici.
"""

from __future__ import annotations

import pandera.pandas as pa

from pipeline.lake.contracts.checks import is_non_negative_decimal, is_positive_int, is_true

InstrumentSilverSchemaV1 = pa.DataFrameSchema(
    name="InstrumentSilverSchemaV1",
    columns={
        "instrument_id": pa.Column(str, unique=True, nullable=False),
        "instrument_type": pa.Column(str, checks=pa.Check.isin(["BTA", "OTA"]), nullable=False),
        "issuer_country": pa.Column(str, checks=pa.Check.str_length(min_value=1)),
        "nominal_unit": pa.Column(
            checks=pa.Check(is_non_negative_decimal, element_wise=False), nullable=False
        ),
        "tenor_days": pa.Column(
            checks=pa.Check(is_positive_int, element_wise=False), nullable=False
        ),
        "rate_pct": pa.Column(
            checks=pa.Check(is_non_negative_decimal, element_wise=False), nullable=False
        ),
        "price_pct": pa.Column(
            checks=pa.Check(is_non_negative_decimal, element_wise=False),
            nullable=True,
            required=False,
        ),
        "issue_date": pa.Column("datetime64[ns]", nullable=False),
        "maturity_date": pa.Column("datetime64[ns]", nullable=False),
        "day_count_convention": pa.Column(
            str, checks=pa.Check.str_length(min_value=1), nullable=False
        ),
        "fee_bps": pa.Column(
            checks=pa.Check(is_non_negative_decimal, element_wise=False), nullable=False
        ),
        "is_synthetic": pa.Column(checks=pa.Check(is_true, element_wise=False), nullable=False),
    },
    checks=pa.Check(
        lambda df: df.apply(lambda row: row["maturity_date"] > row["issue_date"], axis=1),
        element_wise=False,
        error="maturity_date doit être > issue_date",
    ),
    strict=False,
    coerce=False,
)

IDENTITY_COLUMN = "instrument_id"

__all__ = ["InstrumentSilverSchemaV1", "IDENTITY_COLUMN"]
