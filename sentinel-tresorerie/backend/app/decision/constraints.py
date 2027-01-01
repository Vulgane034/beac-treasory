"""Contraintes de placement (F08). Aucune n'est un ratio COBAC."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from backend.app.api.schemas import (
    ConstraintBreach,
    HorizonLiquidityPoint,
    ProposedInvestmentItem,
)
from backend.app.decision.wording import fcfa
from backend.app.investment import price_investment


class ConstraintSet(BaseModel):
    """Paramètres associés à une valeur de `constraints_version`."""

    model_config = ConfigDict(frozen=True)

    version: str
    liquidity_floor: Decimal
    warning_ratio: Decimal


CONSTRAINT_SETS: dict[str, ConstraintSet] = {
    constraint_set.version: constraint_set
    for constraint_set in (
        # HYPOTHESE_DEMO, A_VALIDER_METIER : seuil et marge fictifs.
        ConstraintSet(
            version="v0.1-demo",
            liquidity_floor=Decimal(500_000_000),
            warning_ratio=Decimal("1.2"),
        ),
    )
}

ACTIVE_CONSTRAINT_SET = CONSTRAINT_SETS["v0.1-demo"]


def check_mobilizable_liquidity(
    mobilizable_liquidity: Decimal, items: Sequence[ProposedInvestmentItem], value_date: date
) -> ConstraintBreach | None:
    """Refuse un décaissement à J0 (montants et frais) supérieur au mobilisable."""
    paid = -sum(
        (price_investment(item, value_date).cash_flows[0].amount for item in items), Decimal(0)
    )
    if paid <= mobilizable_liquidity:
        return None
    return ConstraintBreach(
        code="MAX_MOBILIZABLE_LIQUIDITY",
        severity="breach",
        message=(
            f"Placement bloqué : {fcfa(paid)} à payer, frais compris, pour "
            f"{fcfa(mobilizable_liquidity)} mobilisables."
        ),
        metric_value=paid,
        threshold_value=mobilizable_liquidity,
    )


def check_liquidity_floor(
    points: Sequence[HorizonLiquidityPoint], constraint_set: ConstraintSet
) -> ConstraintBreach | None:
    """Compare le point bas de tout l'horizon au seuil minimal, et non le seul dernier jour."""
    floor = constraint_set.liquidity_floor
    lowest = min(points, key=lambda point: point.post_investment_liquidity)
    value = lowest.post_investment_liquidity
    if value >= floor * constraint_set.warning_ratio:
        return None
    where = (
        f"Point bas de {fcfa(value)} à J+{lowest.horizon_day} ({lowest.projected_date:%d/%m/%Y})"
    )
    if value >= floor:
        message = f"{where}, proche du seuil de {fcfa(floor)}."
    else:
        first = next(point for point in points if point.post_investment_liquidity < floor)
        message = f"{where}, sous le seuil de {fcfa(floor)}"
        if first.horizon_day < lowest.horizon_day:
            message += f" ; premier passage sous le seuil à J+{first.horizon_day}"
        message += "."
    return ConstraintBreach(
        code="MIN_LIQUIDITY_FLOOR",
        severity="breach" if value < floor else "warning",
        message=message,
        metric_value=value,
        threshold_value=floor,
    )
