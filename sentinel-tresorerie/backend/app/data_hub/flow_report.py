"""Analyse des flux attendus (F03) : par jour, par nature, et échéances contractuelles."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.app.data_hub.entities import CashFlow

_ZERO = Decimal(0)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class DailyFlows(_Frozen):
    flow_date: date
    inflows: Decimal
    outflows: Decimal


class CategoryTotal(_Frozen):
    category: str
    direction: Literal["inflow", "outflow"]
    amount: Decimal
    share_pct: Decimal
    """Part des flux de même sens, en % (une décimale)."""


class Maturity(_Frozen):
    """Flux contractuel : date et montant connus."""

    flow_id: str
    entity_id: str
    flow_date: date
    direction: Literal["inflow", "outflow"]
    amount: Decimal
    category: str


class FlowReport(_Frozen):
    as_of_date: date
    horizon_days: int
    total_inflows: Decimal
    total_outflows: Decimal
    daily: list[DailyFlows]
    categories: list[CategoryTotal]
    """Du plus gros au plus petit, entrées et sorties mêlées."""
    maturities: list[Maturity]
    outflow_concentration_pct: Decimal | None
    """Part des trois plus grosses sorties contractuelles dans leur total, en %."""


def _share(part: Decimal, total: Decimal) -> Decimal:
    return (part * 100 / total).quantize(Decimal("0.1"), ROUND_HALF_UP)


def build_flow_report(
    flows_by_entity: Mapping[str, Sequence[CashFlow]], as_of_date: date, horizon_days: int
) -> FlowReport:
    """Additionne les flux des entités fournies.

    Un flux entre deux banques du groupe devrait être éliminé : gold ne permet pas encore
    de le reconnaître, et le jeu fictif n'en contient pas (ADR 0004).
    """
    by_day: defaultdict[tuple[date, str], Decimal] = defaultdict(Decimal)
    by_category: defaultdict[tuple[str, Literal["inflow", "outflow"]], Decimal] = defaultdict(
        Decimal
    )
    totals = {"inflow": _ZERO, "outflow": _ZERO}
    maturities: list[Maturity] = []
    for entity_id, flows in flows_by_entity.items():
        for flow in flows:
            by_day[(flow.flow_date, flow.direction)] += flow.amount
            by_category[(flow.category, flow.direction)] += flow.amount
            totals[flow.direction] += flow.amount
            if flow.certainty == "contractual":
                maturities.append(
                    Maturity(
                        flow_id=flow.flow_id,
                        entity_id=entity_id,
                        flow_date=flow.flow_date,
                        direction=flow.direction,
                        amount=flow.amount,
                        category=flow.category,
                    )
                )
    due = sorted((m.amount for m in maturities if m.direction == "outflow"), reverse=True)
    days = [as_of_date + timedelta(days=offset) for offset in range(horizon_days + 1)]
    return FlowReport(
        as_of_date=as_of_date,
        horizon_days=horizon_days,
        total_inflows=totals["inflow"],
        total_outflows=totals["outflow"],
        daily=[
            DailyFlows(
                flow_date=day, inflows=by_day[(day, "inflow")], outflows=by_day[(day, "outflow")]
            )
            for day in days
        ],
        categories=[
            CategoryTotal(
                category=category,
                direction=direction,
                amount=amount,
                share_pct=_share(amount, totals[direction]) if totals[direction] else _ZERO,
            )
            for (category, direction), amount in sorted(
                by_category.items(), key=lambda item: (-item[1], item[0])
            )
        ],
        maturities=sorted(maturities, key=lambda m: (m.flow_date, -m.amount, m.flow_id)),
        outflow_concentration_pct=_share(sum(due[:3], _ZERO), sum(due, _ZERO)) if due else None,
    )
