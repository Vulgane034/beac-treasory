"""Vision groupe (ADR 0004) : chaque banque est jugée seule, puis les positions sont sommées.

Le total ne dit jamais si le groupe est « tenable » : l'excédent d'une banque ne couvre une
autre que si un transfert est possible, ce que seule la Trésorerie peut confirmer.
"""

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from backend.app.data_hub import CashFlow, CashPosition, GroupEntity
from backend.app.decision.brief import OptionStatus
from backend.app.decision.constraints import ConstraintSet, check_liquidity_floor
from backend.app.liquidity import StressReport, project_liquidity, stress_customer_inflows

_ZERO = Decimal(0)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class LiquidityDay(_Frozen):
    horizon_day: int
    projected_date: date
    liquidity: Decimal


class EntitySummary(_Frozen):
    entity: GroupEntity
    available_liquidity: Decimal
    mobilizable_liquidity: Decimal
    total_inflows: Decimal
    total_outflows: Decimal
    lowest_liquidity: Decimal
    lowest_date: date
    end_liquidity: Decimal
    status: OptionStatus
    message: str | None
    """Motif de l'alerte ; None si la banque est tenable."""
    margin_to_floor: Decimal
    """Point bas moins seuil : négatif, c'est le montant qui manque."""
    first_day_below_floor: date | None
    stress_test: StressReport
    projection: list[LiquidityDay]
    source_dataset: str
    contractual_flow_count: int
    estimated_flow_count: int


class GroupView(_Frozen):
    as_of_date: date
    horizon_days: int
    constraint_set: ConstraintSet
    available_liquidity: Decimal
    mobilizable_liquidity: Decimal
    total_inflows: Decimal
    total_outflows: Decimal
    lowest_liquidity: Decimal
    lowest_date: date
    end_liquidity: Decimal
    total_shortfall: Decimal
    """Somme des manques des banques sous le seuil, au plus bas de chacune."""
    entities: list[EntitySummary]
    missing_entities: list[GroupEntity]
    """Entités sans position à cette date : le total du groupe est alors incomplet."""
    projection: list[LiquidityDay]


def _summarize(
    entity: GroupEntity,
    position: CashPosition,
    flows: Sequence[CashFlow],
    constraint_set: ConstraintSet,
    horizon_days: int,
) -> EntitySummary:
    points = project_liquidity(position, flows, [], horizon_days)
    lowest = min(points, key=lambda point: point.post_investment_liquidity)
    breach = check_liquidity_floor(points, constraint_set)
    if breach is None:
        status: OptionStatus = "tenable"
    else:
        status = "breach" if breach.severity == "breach" else "warning"
    floor = constraint_set.liquidity_floor
    end = points[-1].post_investment_liquidity
    outflows = points[-1].cumulative_needs
    contractual = sum(1 for flow in flows if flow.certainty == "contractual")
    return EntitySummary(
        entity=entity,
        available_liquidity=position.available_liquidity,
        mobilizable_liquidity=position.mobilizable_liquidity,
        total_inflows=end - position.available_liquidity + outflows,
        total_outflows=outflows,
        lowest_liquidity=lowest.post_investment_liquidity,
        lowest_date=lowest.projected_date,
        end_liquidity=end,
        status=status,
        message=breach.message if breach else None,
        margin_to_floor=lowest.post_investment_liquidity - floor,
        first_day_below_floor=next(
            (p.projected_date for p in points if p.post_investment_liquidity < floor), None
        ),
        stress_test=stress_customer_inflows(position, flows, [], horizon_days, floor=floor),
        projection=[
            LiquidityDay(
                horizon_day=point.horizon_day,
                projected_date=point.projected_date,
                liquidity=point.post_investment_liquidity,
            )
            for point in points
        ],
        source_dataset=position.source_dataset,
        contractual_flow_count=contractual,
        estimated_flow_count=len(flows) - contractual,
    )


def build_group_view(
    entities: Sequence[GroupEntity],
    positions: Sequence[CashPosition],
    flows_by_entity: Mapping[str, Sequence[CashFlow]],
    constraint_set: ConstraintSet,
    horizon_days: int,
) -> GroupView:
    """`positions` : une par entité, toutes à la même date d'arrêté."""
    dates = {position.as_of_date for position in positions}
    if len(dates) != 1:
        raise ValueError("Les positions du groupe doivent partager une seule date d'arrêté")
    by_id = {position.entity_id: position for position in positions}
    summaries = [
        _summarize(
            entity,
            by_id[entity.entity_id],
            flows_by_entity[entity.entity_id],
            constraint_set,
            horizon_days,
        )
        for entity in entities
        if entity.entity_id in by_id
    ]
    projection = [
        LiquidityDay(
            horizon_day=days[0].horizon_day,
            projected_date=days[0].projected_date,
            liquidity=sum((day.liquidity for day in days), _ZERO),
        )
        for days in zip(*(summary.projection for summary in summaries), strict=True)
    ]
    lowest = min(projection, key=lambda day: day.liquidity)
    return GroupView(
        as_of_date=dates.pop(),
        horizon_days=horizon_days,
        constraint_set=constraint_set,
        available_liquidity=sum((s.available_liquidity for s in summaries), _ZERO),
        mobilizable_liquidity=sum((s.mobilizable_liquidity for s in summaries), _ZERO),
        total_inflows=sum((s.total_inflows for s in summaries), _ZERO),
        total_outflows=sum((s.total_outflows for s in summaries), _ZERO),
        lowest_liquidity=lowest.liquidity,
        lowest_date=lowest.projected_date,
        end_liquidity=projection[-1].liquidity,
        total_shortfall=sum((max(_ZERO, -s.margin_to_floor) for s in summaries), _ZERO),
        entities=summaries,
        missing_entities=[entity for entity in entities if entity.entity_id not in by_id],
        projection=projection,
    )
