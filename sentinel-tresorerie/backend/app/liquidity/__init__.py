"""Liquidity Intelligence Engine : projection avec et sans placement, test de résistance."""

from backend.app.liquidity.projection import ASSUMPTIONS as PROJECTION_ASSUMPTIONS
from backend.app.liquidity.projection import project_liquidity
from backend.app.liquidity.stress import ASSUMPTIONS as STRESS_ASSUMPTIONS
from backend.app.liquidity.stress import StressPoint, StressReport, stress_customer_inflows

ASSUMPTIONS = PROJECTION_ASSUMPTIONS + STRESS_ASSUMPTIONS

__all__ = [
    "ASSUMPTIONS",
    "PROJECTION_ASSUMPTIONS",
    "STRESS_ASSUMPTIONS",
    "StressPoint",
    "StressReport",
    "project_liquidity",
    "stress_customer_inflows",
]
