"""Projection déterministe de la liquidité, avec et sans placement (F03, ticket T3).

Ce n'est pas une prévision statistique : les flux connus sont cumulés tels quels, sans
marge d'incertitude (F04, lot J26-J32).
"""

from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from typing import Protocol

from backend.app.api.schemas import HorizonLiquidityPoint, ProposedInvestmentItem
from backend.app.investment import price_investment

ASSUMPTIONS: tuple[str, ...] = (
    "HYPOTHESE_DEMO : position d'ouverture, les flux du jour d'arrêté comptent dans J0",
    "HYPOTHESE_DEMO : placements réglés à J0, coupons et remboursement disponibles le jour même",
    "HYPOTHESE_DEMO : flux supposés certains, sans marge d'incertitude ni jours fériés",
)


class OpeningPosition(Protocol):
    """Satisfait par CashPosition (gold) comme par ScenarioInput (API)."""

    @property
    def as_of_date(self) -> date: ...
    @property
    def available_liquidity(self) -> Decimal: ...


class DatedFlow(Protocol):
    """Satisfait par CashFlow (gold) comme par ExpectedFlowItem (API)."""

    @property
    def flow_date(self) -> date: ...
    @property
    def direction(self) -> str: ...
    @property
    def amount(self) -> Decimal: ...


def project_liquidity(
    position: OpeningPosition,
    flows: Sequence[DatedFlow],
    proposed_investments: Sequence[ProposedInvestmentItem],
    horizon_days: int,
) -> list[HorizonLiquidityPoint]:
    """Un point par jour, de J0 à J+horizon inclus.

    Les flux postérieurs à l'horizon sont sans effet ; un flux antérieur à l'arrêté est
    refusé, car il est déjà contenu dans la position.
    """
    if horizon_days <= 0:
        raise ValueError("horizon_days doit être strictement positif")
    if any(flow.flow_date < position.as_of_date for flow in flows):
        raise ValueError("Flux antérieur à la date d'arrêté : il serait compté deux fois")

    inflows: defaultdict[int, Decimal] = defaultdict(Decimal)
    outflows: defaultdict[int, Decimal] = defaultdict(Decimal)
    for flow in flows:
        by_day = inflows if flow.direction == "inflow" else outflows
        by_day[(flow.flow_date - position.as_of_date).days] += flow.amount

    investment_flows: defaultdict[int, Decimal] = defaultdict(Decimal)
    for item in proposed_investments:
        for cash_flow in price_investment(item, position.as_of_date).cash_flows:
            investment_flows[cash_flow.day] += cash_flow.amount

    baseline = position.available_liquidity
    investment_effect = Decimal(0)  # écart cumulé avec la référence sans placement
    cumulative_needs = Decimal(0)
    points: list[HorizonLiquidityPoint] = []
    for day in range(horizon_days + 1):
        baseline += inflows[day] - outflows[day]
        investment_effect += investment_flows[day]
        cumulative_needs += outflows[day]
        points.append(
            HorizonLiquidityPoint(
                horizon_day=day,
                projected_date=position.as_of_date + timedelta(days=day),
                baseline_liquidity=baseline,
                post_investment_liquidity=baseline + investment_effect,
                cumulative_needs=cumulative_needs,
            )
        )
    return points
