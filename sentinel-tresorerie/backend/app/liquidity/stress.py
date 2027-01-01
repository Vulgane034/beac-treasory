"""Test de résistance (ticket T2b) : et si les clients versent moins que prévu ?

Seuls les encaissements estimés (`behavioral`) baissent ; les flux contractuels et tous
les décaissements restent inchangés. HYPOTHESE_DEMO : baisse uniforme sur l'horizon.
"""

from collections import defaultdict
from collections.abc import Sequence
from decimal import ROUND_DOWN, Decimal
from itertools import accumulate
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from backend.app.api.schemas import ProposedInvestmentItem
from backend.app.liquidity.projection import DatedFlow, OpeningPosition, project_liquidity

DEFAULT_SHOCKS_PCT = (Decimal(5), Decimal(10), Decimal(20))  # HYPOTHESE_DEMO

ASSUMPTIONS: tuple[str, ...] = (
    "HYPOTHESE_DEMO : résistance testée sur une baisse uniforme des encaissements estimés",
)


class CertaintyFlow(DatedFlow, Protocol):
    @property
    def certainty(self) -> str: ...


class StressPoint(BaseModel):
    model_config = ConfigDict(frozen=True)

    shock_pct: Decimal
    lowest_liquidity: Decimal
    lowest_day: int
    below_floor: bool


class StressReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    points: list[StressPoint]
    max_supported_drop_pct: Decimal
    """Baisse maximale supportée sans passer sous le seuil, arrondie vers le bas.
    0 si le seuil est déjà franchi, 100 si même une baisse totale reste supportable."""


def stress_customer_inflows(
    position: OpeningPosition,
    flows: Sequence[CertaintyFlow],
    proposed_investments: Sequence[ProposedInvestmentItem],
    horizon_days: int,
    *,
    floor: Decimal,
    shocks_pct: Sequence[Decimal] = DEFAULT_SHOCKS_PCT,
) -> StressReport:
    projection = project_liquidity(position, flows, proposed_investments, horizon_days)
    # Encaissements estimés cumulés, jour par jour : une baisse de x % retire x % de ce cumul.
    by_day: defaultdict[int, Decimal] = defaultdict(Decimal)
    for flow in flows:
        if flow.direction == "inflow" and flow.certainty == "behavioral":
            by_day[(flow.flow_date - position.as_of_date).days] += flow.amount
    exposed = list(accumulate(by_day[point.horizon_day] for point in projection))
    liquidity = [point.post_investment_liquidity for point in projection]

    points = []
    for shock in shocks_pct:
        stressed = [
            value - exposure * shock / 100
            for value, exposure in zip(liquidity, exposed, strict=True)
        ]
        lowest = min(stressed)
        points.append(
            StressPoint(
                shock_pct=shock,
                lowest_liquidity=lowest,
                lowest_day=stressed.index(lowest),
                below_floor=lowest < floor,
            )
        )

    supported = Decimal(100)
    for value, exposure in zip(liquidity, exposed, strict=True):
        if value < floor:
            supported = Decimal(0)
        elif exposure:
            supported = min(supported, (value - floor) / exposure * 100)
    return StressReport(
        points=points, max_supported_drop_pct=supported.quantize(Decimal("0.1"), ROUND_DOWN)
    )
