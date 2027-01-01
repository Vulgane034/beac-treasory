"""Échéancier de trésorerie (F03) : fonction pure, sans prévision ni placement."""

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from backend.app.data_hub.entities import CashFlow, CashPosition


class LadderDay(BaseModel):
    model_config = ConfigDict(frozen=True)

    horizon_day: int
    flow_date: date
    inflows: Decimal
    outflows: Decimal
    closing_liquidity: Decimal


class CashLadder(BaseModel):
    model_config = ConfigDict(frozen=True)

    days: list[LadderDay]
    total_inflows: Decimal
    total_outflows: Decimal
    is_synthetic: bool

    @property
    def net_flow(self) -> Decimal:
        return self.total_inflows - self.total_outflows

    @property
    def lowest_day(self) -> LadderDay:
        """Premier jour où la liquidité atteint son point bas."""
        return min(self.days, key=lambda day: day.closing_liquidity)


def compute_cash_position_ladder(
    position: CashPosition, flows: Sequence[CashFlow], horizon_days: int
) -> CashLadder:
    """Cumule les flux jour par jour, de J0 à J+horizon.

    HYPOTHESE_DEMO : la position est celle d'ouverture, donc un flux daté du jour
    d'arrêté compte dans J0. Un flux hors fenêtre est une erreur d'appel, pas un cas
    à ignorer.
    """
    if horizon_days <= 0:
        raise ValueError("horizon_days doit être strictement positif")
    last_date = position.as_of_date + timedelta(days=horizon_days)
    outside = [f.flow_id for f in flows if not position.as_of_date <= f.flow_date <= last_date]
    if outside:
        raise ValueError(f"Flux hors de la fenêtre de projection : {', '.join(outside[:5])}")

    zero = Decimal(0)
    days: list[LadderDay] = []
    closing = position.available_liquidity
    for horizon_day in range(horizon_days + 1):
        current = position.as_of_date + timedelta(days=horizon_day)
        today = [f for f in flows if f.flow_date == current]
        inflows = sum((f.amount for f in today if f.direction == "inflow"), zero)
        outflows = sum((f.amount for f in today if f.direction == "outflow"), zero)
        closing += inflows - outflows
        days.append(
            LadderDay(
                horizon_day=horizon_day,
                flow_date=current,
                inflows=inflows,
                outflows=outflows,
                closing_liquidity=closing,
            )
        )
    return CashLadder(
        days=days,
        total_inflows=sum((d.inflows for d in days), zero),
        total_outflows=sum((d.outflows for d in days), zero),
        is_synthetic=position.is_synthetic or any(f.is_synthetic for f in flows),
    )
