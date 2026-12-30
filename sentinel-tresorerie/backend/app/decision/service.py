"""Simulation d'un scénario : placement, liquidité, contraintes, fiche (F07, F08, F09).

Fonction pure : la lecture de la base et la conservation des fiches restent à l'API.
"""

from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import NamedTuple

from backend.app.api.schemas import (
    ExpectedFlowItem,
    HorizonLiquidityPoint,
    ProposedInvestmentItem,
    ScenarioInput,
    ScenarioResult,
)
from backend.app.data_hub import CashFlow, CashPosition, Instrument
from backend.app.decision.brief import (
    ComparedOption,
    DecisionBrief,
    DecisionImpacts,
    OpeningSituation,
    OptionStatus,
)
from backend.app.decision.constraints import (
    ConstraintSet,
    check_liquidity_floor,
    check_mobilizable_liquidity,
)
from backend.app.decision.wording import fcfa
from backend.app.investment import ASSUMPTIONS as INVESTMENT_ASSUMPTIONS
from backend.app.investment import aggregate_investments, price_investment
from backend.app.liquidity import (
    PROJECTION_ASSUMPTIONS,
    STRESS_ASSUMPTIONS,
    project_liquidity,
    stress_customer_inflows,
)

REFERENCE_LABEL = "Sans placement"

LIMITS: tuple[str, ...] = (
    "Conventions BTA et OTA issues de documents BEAC de 2020, non validées par un spécialiste.",
    "Seuil de liquidité fictif : ce n'est pas un ratio COBAC.",
    "Projection des flux connus, et non prévision : aucune marge d'incertitude.",
    "Jours fériés, fiscalité et coût de financement ignorés.",
    "Aide à la décision : aucun ordre n'est transmis, la décision revient à un responsable.",
)


class SimulationOutcome(NamedTuple):
    result: ScenarioResult
    brief: DecisionBrief | None
    """None quand le placement est bloqué."""


def simulate_scenario(
    scenario: ScenarioInput,
    position: CashPosition,
    published_flows: Sequence[CashFlow],
    catalog: Sequence[Instrument],
    constraint_set: ConstraintSet,
    *,
    calculation_version: str,
    generated_at: datetime,
) -> SimulationOutcome:
    """`expected_flows` absent : flux publiés par le Data Hub. Liste fournie, même vide : elle
    fait foi. Tout écart avec les données publiées est signalé dans les hypothèses."""
    flows_are_entered = "expected_flows" in scenario.model_fields_set
    flows: Sequence[ExpectedFlowItem] | Sequence[CashFlow] = (
        scenario.expected_flows if flows_are_entered else published_flows
    )
    items = scenario.proposed_investments
    horizon = scenario.forecast_horizon_days
    mobilizable = min(position.mobilizable_liquidity, scenario.available_liquidity)

    points = project_liquidity(scenario, flows, items, horizon)
    metrics = aggregate_investments(
        items,
        scenario.as_of_date,
        residual_liquidity_end_of_horizon=points[-1].post_investment_liquidity,
    )
    blocking = check_mobilizable_liquidity(mobilizable, items, scenario.as_of_date)
    breaches = [
        breach
        for breach in (blocking, check_liquidity_floor(points, constraint_set))
        if breach is not None
    ]
    notes = _entered_data_notes(scenario, position, catalog, flows_are_entered)
    if items:
        notes.append(
            f"Comparé au scénario sans placement : liquidité résiduelle à J+{horizon} de "
            f"{fcfa(points[-1].post_investment_liquidity)} contre "
            f"{fcfa(points[-1].baseline_liquidity)}."
        )
    assumptions = [
        *notes,
        *INVESTMENT_ASSUMPTIONS,
        *PROJECTION_ASSUMPTIONS,
        f"HYPOTHESE_DEMO : seuil minimal de {fcfa(constraint_set.liquidity_floor)} "
        f"({constraint_set.version})",
    ]
    result = ScenarioResult(
        scenario_id=scenario.scenario_id,
        liquidity_by_horizon=points,
        investment_metrics=metrics,
        constraint_breaches=breaches,
        assumptions=assumptions,
        calculation_version=calculation_version,
        generated_at=generated_at,
    )
    if blocking is not None:
        return SimulationOutcome(result, None)

    reference = _compared_option(REFERENCE_LABEL, scenario, flows, [], constraint_set)
    proposed = _compared_option(_label(items), scenario, flows, items, constraint_set)
    flow_source = (
        f"Flux saisis dans le scénario ({len(flows)})"
        if flows_are_entered
        else f"gold.cash_flow : {position.source_dataset} ({len(flows)} flux)"
    )
    brief = DecisionBrief(
        brief_id=f"DB-{scenario.scenario_id}",
        scenario_id=scenario.scenario_id,
        entity_id=position.entity_id,
        as_of_date=scenario.as_of_date,
        generated_at=generated_at,
        calculation_version=calculation_version,
        constraints_version=constraint_set.version,
        opening_situation=_opening_situation(scenario, points, mobilizable),
        data_sources=[
            f"gold.cash_position : {position.source_dataset}"
            + (" (données fictives)" if position.is_synthetic else ""),
            flow_source,
        ],
        assumptions=[*assumptions, *STRESS_ASSUMPTIONS],
        compared_options=[reference, proposed] if items else [reference],
        impacts=DecisionImpacts(
            net_interest=proposed.net_interest,
            lowest_liquidity_delta=proposed.lowest_liquidity - reference.lowest_liquidity,
            residual_liquidity_delta=proposed.residual_liquidity_end_of_horizon
            - reference.residual_liquidity_end_of_horizon,
        ),
        stress_test=stress_customer_inflows(
            scenario, flows, items, horizon, floor=constraint_set.liquidity_floor
        ),
        constraint_breaches=breaches,
        limits=list(LIMITS),
    )
    return SimulationOutcome(result, brief)


def _label(items: Sequence[ProposedInvestmentItem]) -> str:
    """Ex. « 2,0 Md FCFA en BTA 91 jours + 500 M FCFA en OTA 731 jours »."""
    if not items:
        return REFERENCE_LABEL
    return " + ".join(
        f"{fcfa(item.amount)} en {item.instrument_type} {item.tenor_days} jours" for item in items
    )


def _opening_situation(
    scenario: ScenarioInput,
    points: Sequence[HorizonLiquidityPoint],
    mobilizable: Decimal,
) -> OpeningSituation:
    outflows = points[-1].cumulative_needs
    return OpeningSituation(
        available_liquidity=scenario.available_liquidity,
        mobilizable_liquidity=mobilizable,
        horizon_days=scenario.forecast_horizon_days,
        total_inflows=points[-1].baseline_liquidity - scenario.available_liquidity + outflows,
        total_outflows=outflows,
    )


def _compared_option(
    label: str,
    scenario: ScenarioInput,
    flows: Sequence[ExpectedFlowItem] | Sequence[CashFlow],
    items: Sequence[ProposedInvestmentItem],
    constraint_set: ConstraintSet,
) -> ComparedOption:
    points = project_liquidity(scenario, flows, items, scenario.forecast_horizon_days)
    lowest = min(points, key=lambda point: point.post_investment_liquidity)
    residual = points[-1].post_investment_liquidity
    metrics = aggregate_investments(
        items, scenario.as_of_date, residual_liquidity_end_of_horizon=residual
    )
    breach = check_liquidity_floor(points, constraint_set)
    if breach is None:
        status: OptionStatus = "tenable"
    else:
        status = "breach" if breach.severity == "breach" else "warning"
    return ComparedOption(
        label=label,
        total_invested=metrics.total_invested,
        net_interest=sum(
            (price_investment(item, scenario.as_of_date).net_interest for item in items),
            Decimal(0),
        ),
        net_yield_pct=metrics.weighted_net_yield_pct,
        lowest_liquidity=lowest.post_investment_liquidity,
        lowest_date=lowest.projected_date,
        residual_liquidity_end_of_horizon=residual,
        status=status,
    )


def _entered_data_notes(
    scenario: ScenarioInput,
    position: CashPosition,
    catalog: Sequence[Instrument],
    flows_are_entered: bool,
) -> list[str]:
    """Signale ce que l'utilisateur a changé par rapport aux données publiées."""
    notes = []
    if scenario.available_liquidity != position.available_liquidity:
        notes.append(
            f"SAISIE : disponible de départ de {fcfa(scenario.available_liquidity)}, au lieu de "
            f"{fcfa(position.available_liquidity)} publiés."
        )
    if flows_are_entered:
        notes.append("SAISIE : flux saisis dans le scénario, à la place des flux publiés.")
    published = {
        instrument.instrument_id: (
            instrument.instrument_type,
            instrument.rate_pct,
            instrument.tenor_days,
            instrument.fee_bps,
        )
        for instrument in catalog
    }
    for item in scenario.proposed_investments:
        entered = (item.instrument_type, item.rate_pct, item.tenor_days, item.fee_bps)
        if item.instrument_id not in published:
            notes.append(f"SAISIE : titre {item.instrument_id} absent du catalogue.")
        elif published[item.instrument_id] != entered:
            notes.append(
                f"SAISIE : taux, durée ou frais de {item.instrument_id} différents du catalogue."
            )
    return notes
