"""Contrat de donnée Silver — `treasury_cash_flow` (ticket T1.2).

Référence : docs/data-contracts/treasury_cash_flow.md, docs/data-governance.md §2.
Toute valeur monétaire est un `decimal.Decimal` exact (jamais un float), validée
par un `Check` de type+valeur plutôt qu'un dtype pandera déclaré : le dtype
pandas réel d'une colonne "duck-typée" (Decimal/bool/int portés en Python pur)
dépend de la présence ou non de valeurs manquantes dans le lot (`object` si des
`None` sont mélangés, le type natif sinon) — déclarer un dtype fixe produirait
des faux rejets selon la composition du lot. La conversion est faite
explicitement par `pipeline.lake.contracts.readers` avant validation.
"""

from __future__ import annotations

import pandera.pandas as pa

from pipeline.lake.contracts.checks import is_non_negative_decimal, is_true

CashFlowSilverSchemaV1 = pa.DataFrameSchema(
    name="CashFlowSilverSchemaV1",
    columns={
        "flow_id": pa.Column(str, unique=True, nullable=False),
        "flow_date": pa.Column("datetime64[ns]", nullable=False),
        "direction": pa.Column(str, checks=pa.Check.isin(["inflow", "outflow"]), nullable=False),
        "amount": pa.Column(
            checks=pa.Check(is_non_negative_decimal, element_wise=False), nullable=False
        ),
        "currency": pa.Column(str, checks=pa.Check.equal_to("XAF"), nullable=False),
        "category": pa.Column(str, checks=pa.Check.str_length(min_value=1), nullable=False),
        "certainty": pa.Column(
            str, checks=pa.Check.isin(["contractual", "behavioral"]), nullable=False
        ),
        "source_dataset": pa.Column(str, nullable=False),
        "is_synthetic": pa.Column(checks=pa.Check(is_true, element_wise=False), nullable=False),
    },
    strict=False,
    coerce=False,
)

IDENTITY_COLUMN = "flow_id"

__all__ = ["CashFlowSilverSchemaV1", "IDENTITY_COLUMN"]
