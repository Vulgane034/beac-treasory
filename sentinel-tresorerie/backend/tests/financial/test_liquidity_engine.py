"""Tests du ticket T3 : projection de liquidité avec et sans placement."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from backend.app.api.schemas import (
    ExpectedFlowItem,
    HorizonLiquidityPoint,
    ProposedInvestmentItem,
    ScenarioInput,
)
from backend.app.data_hub import (
    compute_cash_position_ladder,
    load_cash_flows,
    load_cash_position,
    load_instrument_catalog,
)
from backend.app.decision import check_mobilizable_liquidity
from backend.app.liquidity import (
    ASSUMPTIONS,
    StressReport,
    project_liquidity,
    stress_customer_inflows,
)
from pipeline.lake.run_batch import run_batch
from scripts.generate_synthetic_data import DEFAULT_AS_OF, OUTPUT_DIR

BILLION = Decimal(1_000_000_000)


def _flow(day: int, signed_amount: int) -> ExpectedFlowItem:
    return ExpectedFlowItem(
        flow_date=DEFAULT_AS_OF + timedelta(days=day),
        direction="inflow" if signed_amount > 0 else "outflow",
        amount=Decimal(abs(signed_amount)),
        category="test",
    )


def _placement(amount: int | Decimal, tenor: int, rate: str = "0") -> ProposedInvestmentItem:
    return ProposedInvestmentItem(
        instrument_id="BTA-TEST",
        instrument_type="BTA",
        amount=Decimal(amount),
        rate_pct=Decimal(rate),
        tenor_days=tenor,
    )


def _project(
    horizon: int, flows: list[ExpectedFlowItem], placements: list[ProposedInvestmentItem]
) -> list[HorizonLiquidityPoint]:
    scenario = ScenarioInput(
        scenario_id="T3",
        as_of_date=DEFAULT_AS_OF,
        available_liquidity=Decimal(1000),
        forecast_horizon_days=horizon,
        expected_flows=flows,
        proposed_investments=placements,
        constraints_version="test",
    )
    return project_liquidity(
        scenario, scenario.expected_flows, scenario.proposed_investments, horizon
    )


def _after(points: list[HorizonLiquidityPoint]) -> list[Decimal]:
    return [p.post_investment_liquidity for p in points]


def test_minimal_horizon_without_flow_nor_placement() -> None:
    points = _project(1, [], [])
    assert [p.horizon_day for p in points] == [0, 1]
    assert [p.projected_date for p in points] == [date(2027, 1, 4), date(2027, 1, 5)]
    assert _after(points) == [1000, 1000]
    assert [p.cumulative_needs for p in points] == [0, 0]


def test_flows_accumulate_including_several_on_the_same_day() -> None:
    points = _project(3, [_flow(0, -100), _flow(2, -300), _flow(2, -50), _flow(2, 80)], [])
    assert [p.baseline_liquidity for p in points] == [900, 900, 630, 630]
    assert [p.cumulative_needs for p in points] == [100, 100, 450, 450]


def test_without_placement_both_curves_are_identical() -> None:
    points = _project(5, [_flow(1, -10), _flow(4, 30)], [])
    assert _after(points) == [p.baseline_liquidity for p in points]


@pytest.mark.parametrize(
    ("tenor", "expected"),
    [
        (3, [600, 600, 600, 1000]),  # échéance le dernier jour : réintégré
        (4, [600, 600, 600, 600]),  # un jour après l'horizon : jamais réintégré
    ],
)
def test_maturity_at_the_edge_of_the_horizon(tenor: int, expected: list[int]) -> None:
    assert _after(_project(3, [], [_placement(400, tenor)])) == expected


def test_placements_return_at_their_own_maturity_with_interest() -> None:
    # 36 % x 1/360 = 0,1 % : 999 versés pour 1000 de nominal, rendu le lendemain.
    # 1 versé sans intérêt, rendu à J+2.
    points = _project(3, [], [_placement(999, 1, "36"), _placement(1, 2)])
    assert _after(points) == [0, 1000, 1001, 1001]
    assert {p.baseline_liquidity for p in points} == {Decimal(1000)}


def test_fees_leave_on_day_zero() -> None:
    item = _placement(400, 30).model_copy(update={"fee_bps": Decimal(100)})
    assert _after(_project(1, [], [item])) == [596, 596]


def test_ota_coupon_inside_the_horizon_is_received() -> None:
    ota = _placement(365, 731, "10").model_copy(update={"instrument_type": "OTA"})
    points = _project(400, [], [ota])
    assert points[364].post_investment_liquidity == 635
    assert points[365].post_investment_liquidity == Decimal("671.5")


def test_flow_after_the_horizon_has_no_effect() -> None:
    assert _after(_project(2, [_flow(3, -500)], [])) == [1000, 1000, 1000]


def test_flow_before_the_cutoff_is_refused() -> None:
    with pytest.raises(ValueError, match="deux fois"):
        _project(2, [_flow(-1, -500)], [])


def test_horizon_must_be_positive() -> None:
    scenario = ScenarioInput(
        scenario_id="T3",
        as_of_date=DEFAULT_AS_OF,
        available_liquidity=Decimal(1),
        forecast_horizon_days=1,
        constraints_version="test",
    )
    with pytest.raises(ValueError, match="positif"):
        project_liquidity(scenario, [], [], 0)


def test_every_assumption_is_tagged() -> None:
    assert all(text.startswith("HYPOTHESE_DEMO") for text in ASSUMPTIONS)


@pytest.mark.parametrize(
    ("invested", "lowest", "final"),
    [("0", "2.9", "3.5"), ("2", "0.9", "1.5"), ("3", "-0.1", "0.5"), ("4", "-1.1", "-0.5")],
)
def test_demo_scenarios_from_gold(
    lake_session: Session, lake_root: Path, invested: str, lowest: str, final: str
) -> None:
    """Tableau de résultats attendus du ticket T4, sur le jeu réellement publié."""
    run_batch(OUTPUT_DIR, session=lake_session, lake_root=lake_root)
    position = load_cash_position(lake_session, DEFAULT_AS_OF, "BQ-A")
    flows = load_cash_flows(lake_session, DEFAULT_AS_OF, 30, "BQ-A")
    bta = load_instrument_catalog(lake_session)[0]
    amount = Decimal(invested) * BILLION
    placements = [_placement(amount, bta.tenor_days, str(bta.rate_pct))] if amount else []

    points = project_liquidity(position, flows, placements, 30)

    ladder = compute_cash_position_ladder(position, flows, 30)
    assert [p.baseline_liquidity for p in points] == [d.closing_liquidity for d in ladder.days]
    low_point = min(points, key=lambda p: p.post_investment_liquidity)
    assert low_point.horizon_day == 25
    assert low_point.post_investment_liquidity == Decimal(lowest) * BILLION
    assert points[-1].post_investment_liquidity == Decimal(final) * BILLION


# --- Test de résistance


def _stress(
    flows: list[ExpectedFlowItem], placements: list[ProposedInvestmentItem], floor: int = 0
) -> StressReport:
    scenario = ScenarioInput(
        scenario_id="T2b",
        as_of_date=DEFAULT_AS_OF,
        available_liquidity=Decimal(1000),
        forecast_horizon_days=3,
        constraints_version="test",
    )
    return stress_customer_inflows(scenario, flows, placements, 3, floor=Decimal(floor))


def test_stress_cuts_only_estimated_inflows() -> None:
    contractual = _flow(1, 100).model_copy(update={"certainty": "contractual"})
    report = _stress([contractual, _flow(1, 500), _flow(2, -1400)], [], floor=100)
    # J+2 : 1000 + 100 + 500 - 1400 = 200 ; une baisse de x % retire 5 par point.
    assert [(p.lowest_liquidity, p.lowest_day) for p in report.points] == [
        (175, 2),
        (150, 2),
        (100, 2),
    ]
    assert [p.below_floor for p in report.points] == [False, False, False]
    assert report.max_supported_drop_pct == 20


def test_stress_when_the_floor_is_already_crossed() -> None:
    assert _stress([_flow(1, 10)], [_placement(950, 90)], floor=100).max_supported_drop_pct == 0


def test_stress_without_customer_inflow_supports_any_drop() -> None:
    assert _stress([_flow(1, -10)], []).max_supported_drop_pct == 100


def test_supported_drop_is_consistent_with_the_projection(
    lake_session: Session, lake_root: Path
) -> None:
    """2 Md placés dans la démo : tenable, mais seulement jusqu'à 4,8 % de baisse."""
    run_batch(OUTPUT_DIR, session=lake_session, lake_root=lake_root)
    position = load_cash_position(lake_session, DEFAULT_AS_OF, "BQ-A")
    flows = load_cash_flows(lake_session, DEFAULT_AS_OF, 30, "BQ-A")
    bta = load_instrument_catalog(lake_session)[0]
    item = ProposedInvestmentItem(
        instrument_id=bta.instrument_id,
        instrument_type=bta.instrument_type,
        amount=2 * BILLION,
        rate_pct=bta.rate_pct,
        tenor_days=bta.tenor_days,
        fee_bps=bta.fee_bps,
    )
    report = stress_customer_inflows(
        position,
        flows,
        [item],
        30,
        floor=BILLION / 2,
        shocks_pct=[Decimal("4.8"), Decimal("4.9")],
    )
    assert report.max_supported_drop_pct == Decimal("4.8")
    assert [p.below_floor for p in report.points] == [False, True]
    assert report.points[0].lowest_day == 25


# --- Montant mobilisable


@pytest.mark.parametrize(("amount", "refused"), [(8000, False), (8001, True)])
def test_mobilizable_limit(amount: int, refused: bool) -> None:
    breach = check_mobilizable_liquidity(Decimal(8000), [_placement(amount, 91)], DEFAULT_AS_OF)
    assert (breach is not None) is refused


def test_mobilizable_limit_counts_fees_and_every_placement() -> None:
    item = _placement(4000, 91).model_copy(update={"fee_bps": Decimal(1)})
    breach = check_mobilizable_liquidity(Decimal(8000), [item, item], DEFAULT_AS_OF)
    assert breach is not None
    assert (breach.metric_value, breach.threshold_value) == (Decimal("8000.8"), Decimal(8000))
