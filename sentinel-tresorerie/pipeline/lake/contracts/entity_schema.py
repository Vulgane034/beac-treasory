"""Contrat de donnée Silver — `treasury_entity` (ticket T8).

Référence : docs/data-contracts/treasury_entity.md, ADR 0004.
"""

from __future__ import annotations

import pandera.pandas as pa

from pipeline.lake.contracts.checks import is_true

EntitySilverSchemaV1 = pa.DataFrameSchema(
    name="EntitySilverSchemaV1",
    columns={
        "entity_id": pa.Column(str, unique=True, nullable=False),
        "entity_name": pa.Column(str, checks=pa.Check.str_length(min_value=1), nullable=False),
        "country": pa.Column(str, checks=pa.Check.str_length(min_value=1), nullable=False),
        "is_synthetic": pa.Column(checks=pa.Check(is_true, element_wise=False), nullable=False),
    },
    strict=False,
    coerce=False,
)

IDENTITY_COLUMN = "entity_id"

__all__ = ["EntitySilverSchemaV1", "IDENTITY_COLUMN"]
