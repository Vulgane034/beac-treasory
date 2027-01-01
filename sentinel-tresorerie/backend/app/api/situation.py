"""Situation publiée : tout ce dont le cockpit a besoin avant la première simulation."""

from pydantic import BaseModel

from backend.app.api.schemas import HorizonLiquidityPoint
from backend.app.data_hub import CashPosition, Instrument
from backend.app.decision import ConstraintSet


class TreasurySituation(BaseModel):
    position: CashPosition
    instruments: list[Instrument]
    constraint_set: ConstraintSet
    projection: list[HorizonLiquidityPoint]
    """Projection sans placement, de J0 à J+horizon."""
