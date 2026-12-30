"""Routeurs versionnés (/api/v1) pour le socle SENTINEL TREASURY & ALM."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from backend.app.api.schemas import ContractsMetaResponse, ScenarioInput, ScenarioResult
from backend.app.api.situation import TreasurySituation
from backend.app.core.config import Settings, get_settings
from backend.app.core.database import get_session
from backend.app.core.security import Role, require_roles
from backend.app.data_hub import (
    AmbiguousEntityError,
    CashPositionNotFoundError,
    FlowReport,
    build_flow_report,
    load_cash_position,
    load_entities,
    load_flows_of,
    load_group_positions,
    load_instrument_catalog,
    load_latest_as_of_date,
)
from backend.app.decision import (
    ACTIVE_CONSTRAINT_SET,
    CONSTRAINT_SETS,
    BriefStore,
    DecisionBrief,
    GroupView,
    build_group_view,
    simulate_scenario,
)
from backend.app.liquidity import project_liquidity
from backend.app.market import (
    MarketView,
    build_market_view,
    load_market_auctions,
    load_market_observations,
)
from backend.app.risk import (
    NormsView,
    RiskView,
    build_norms_view,
    build_risk_view,
    load_counterparties,
    load_exposures,
    load_regulatory_balances,
)

logger = structlog.get_logger("sentinel.decision")

router = APIRouter()


@contextmanager
def _data_hub_errors() -> Iterator[None]:
    try:
        yield
    except CashPositionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except AmbiguousEntityError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc


def get_brief_store(request: Request) -> BriefStore:
    store: BriefStore = request.app.state.brief_store
    return store


@router.get(
    "/contracts/meta",
    response_model=ContractsMetaResponse,
    summary="Métadonnées des contrats et versions actives",
)
def get_contracts_meta(
    _role: Role = Depends(require_roles(Role.ADMIN, Role.ANALYST, Role.VALIDATOR, Role.AUDITOR)),
    settings: Settings = Depends(get_settings),
) -> ContractsMetaResponse:
    """Expose la version des contrats inter-agents et les entités du domaine."""
    return ContractsMetaResponse(
        contracts_version=settings.contracts_version,
        calculation_version=settings.calculation_version,
        entities=[
            "CashPosition",
            "CashFlow",
            "Maturity",
            "Instrument",
            "Scenario",
            "Constraint",
            "Forecast",
            "DecisionBrief",
        ],
    )


@router.get(
    "/treasury/situation",
    response_model=TreasurySituation,
    summary="Position publiée, catalogue, contraintes et projection sans placement",
    responses={
        404: {"description": "Aucune position publiée"},
        503: {"description": "Base de données indisponible"},
    },
)
def get_treasury_situation(
    entity_id: str | None = None,
    as_of_date: date | None = None,
    horizon_days: int = Query(default=30, gt=0, le=3650),
    _role: Role = Depends(require_roles(Role.ANALYST, Role.VALIDATOR, Role.AUDITOR)),
    session: Session = Depends(get_session),
) -> TreasurySituation:
    """Sans `as_of_date`, le dernier arrêté publié est utilisé."""
    with _data_hub_errors():
        position = load_cash_position(
            session, as_of_date or load_latest_as_of_date(session), entity_id
        )
        flows = load_flows_of(session, [position], horizon_days)[position.entity_id]
    return TreasurySituation(
        position=position,
        instruments=load_instrument_catalog(session),
        constraint_set=ACTIVE_CONSTRAINT_SET,
        projection=project_liquidity(position, flows, [], horizon_days),
    )


@router.get(
    "/treasury/group",
    response_model=GroupView,
    summary="Vision groupe : chaque entité jugée seule, puis le total",
    responses={
        404: {"description": "Aucune position publiée"},
        503: {"description": "Base de données indisponible"},
    },
)
def get_group_view(
    as_of_date: date | None = None,
    horizon_days: int = Query(default=30, gt=0, le=3650),
    _role: Role = Depends(require_roles(Role.ANALYST, Role.VALIDATOR, Role.AUDITOR)),
    session: Session = Depends(get_session),
) -> GroupView:
    with _data_hub_errors():
        positions = load_group_positions(session, as_of_date or load_latest_as_of_date(session))
        return build_group_view(
            load_entities(session),
            positions,
            load_flows_of(session, positions, horizon_days),
            ACTIVE_CONSTRAINT_SET,
            horizon_days,
        )


@router.get(
    "/treasury/flows",
    response_model=FlowReport,
    summary="Flux attendus par jour et par nature, et échéances contractuelles",
    responses={
        404: {"description": "Aucune position publiée"},
        503: {"description": "Base de données indisponible"},
    },
)
def get_flow_report(
    entity_id: str | None = None,
    as_of_date: date | None = None,
    horizon_days: int = Query(default=30, gt=0, le=3650),
    _role: Role = Depends(require_roles(Role.ANALYST, Role.VALIDATOR, Role.AUDITOR)),
    session: Session = Depends(get_session),
) -> FlowReport:
    """Sans `entity_id` : tout le groupe."""
    with _data_hub_errors():
        cutoff = as_of_date or load_latest_as_of_date(session)
        if entity_id is None:
            positions = load_group_positions(session, cutoff)
        else:
            positions = [load_cash_position(session, cutoff, entity_id)]
        return build_flow_report(
            load_flows_of(session, positions, horizon_days), cutoff, horizon_days
        )


@router.get(
    "/risk/exposures",
    response_model=RiskView,
    summary="Engagements par contrepartie, limites et qualité des créances",
    responses={
        404: {"description": "Aucune position publiée"},
        503: {"description": "Base de données indisponible"},
    },
)
def get_risk_view(
    as_of_date: date | None = None,
    horizon_days: int = Query(default=30, gt=0, le=3650),
    _role: Role = Depends(require_roles(Role.ANALYST, Role.VALIDATOR, Role.AUDITOR)),
    session: Session = Depends(get_session),
) -> RiskView:
    with _data_hub_errors():
        positions = load_group_positions(session, as_of_date or load_latest_as_of_date(session))
        cutoff = positions[0].as_of_date
        return build_risk_view(
            load_counterparties(session),
            load_exposures(session, cutoff),
            positions,
            load_regulatory_balances(session, cutoff, [p.entity_id for p in positions]),
            load_flows_of(session, positions, horizon_days),
            ACTIVE_CONSTRAINT_SET,
            horizon_days,
        )


@router.get(
    "/risk/norms",
    response_model=NormsView,
    summary="Normes COBAC et BEAC, banque par banque",
    responses={
        404: {"description": "Aucune position ou aucun bilan publié"},
        503: {"description": "Base de données indisponible"},
    },
)
def get_norms_view(
    as_of_date: date | None = None,
    _role: Role = Depends(require_roles(Role.ANALYST, Role.VALIDATOR, Role.AUDITOR)),
    session: Session = Depends(get_session),
) -> NormsView:
    with _data_hub_errors():
        positions = load_group_positions(session, as_of_date or load_latest_as_of_date(session))
        cutoff = positions[0].as_of_date
        return build_norms_view(
            positions,
            load_regulatory_balances(session, cutoff, [p.entity_id for p in positions]),
            load_exposures(session, cutoff),
            load_counterparties(session),
        )


@router.get(
    "/market/overview",
    response_model=MarketView,
    summary="Marché CEMAC : courbes, adjudications et secondaire (données publiques réelles)",
    responses={503: {"description": "Base de données indisponible"}},
)
def get_market_view(
    _role: Role = Depends(require_roles(Role.ANALYST, Role.VALIDATOR, Role.AUDITOR)),
    session: Session = Depends(get_session),
) -> MarketView:
    return build_market_view(load_market_observations(session), load_market_auctions(session))


@router.post(
    "/scenarios/simulate",
    response_model=ScenarioResult,
    summary="Simulation déterministe d'un scénario de placement",
    responses={
        404: {"description": "Aucune position publiée à cette date"},
        503: {"description": "Base de données indisponible"},
    },
)
def simulate(
    scenario: ScenarioInput,
    entity_id: str | None = None,
    role: Role = Depends(require_roles(Role.ANALYST, Role.VALIDATOR)),
    settings: Settings = Depends(get_settings),
    session: Session = Depends(get_session),
    store: BriefStore = Depends(get_brief_store),
) -> ScenarioResult:
    """Sans `expected_flows`, la simulation utilise les flux publiés à la date d'arrêté.
    `entity_id` désigne la banque qui place ; il est obligatoire dès que le groupe en compte
    plusieurs.

    Un placement supérieur au montant mobilisable est bloqué : le résultat l'explique, mais
    aucune fiche de décision n'est produite.
    """
    constraint_set = CONSTRAINT_SETS.get(scenario.constraints_version)
    if constraint_set is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Version de contraintes inconnue : {scenario.constraints_version}",
        )
    with _data_hub_errors():
        position = load_cash_position(session, scenario.as_of_date, entity_id)
    try:
        outcome = simulate_scenario(
            scenario,
            position,
            load_flows_of(session, [position], scenario.forecast_horizon_days)[position.entity_id],
            load_instrument_catalog(session),
            constraint_set,
            calculation_version=settings.calculation_version,
            generated_at=datetime.now(UTC),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    except ArithmeticError as exc:  # montant ou durée hors des limites de calcul
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Montant, taux ou durée hors des limites de calcul.",
        ) from exc
    store.save(scenario.scenario_id, outcome.brief)
    logger.info(  # trace technique ; la piste d'audit persistée relève du lot J33-J38
        "scenario_simulated",
        scenario_id=scenario.scenario_id,
        role=role.value,
        breaches=[breach.code for breach in outcome.result.constraint_breaches],
    )
    return outcome.result


@router.get(
    "/decisions/{scenario_id}/brief",
    response_model=DecisionBrief,
    summary="Fiche de décision de la dernière simulation d'un scénario",
    responses={
        404: {"description": "Scénario non simulé"},
        409: {"description": "Placement bloqué : pas de fiche"},
    },
)
def get_decision_brief(
    scenario_id: str,
    _role: Role = Depends(require_roles(Role.ANALYST, Role.VALIDATOR, Role.AUDITOR)),
    store: BriefStore = Depends(get_brief_store),
) -> DecisionBrief:
    try:
        brief = store.get(scenario_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aucune simulation en mémoire pour ce scénario.",
        ) from exc
    if brief is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Placement bloqué : il dépasse la liquidité mobilisable, aucune fiche.",
        )
    return brief
