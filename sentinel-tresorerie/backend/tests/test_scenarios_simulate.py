"""Tests du ticket T4 : simulation, contraintes et fiche de décision par l'API."""

from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.api.schemas import HorizonLiquidityPoint, ScenarioResult
from backend.app.core.config import Settings, get_settings
from backend.app.core.database import get_session
from backend.app.decision import CONSTRAINT_SETS, BriefStore, check_liquidity_floor
from backend.app.decision.wording import fcfa
from backend.app.main import create_app
from pipeline.lake.run_batch import run_batch
from scripts.generate_synthetic_data import DEFAULT_AS_OF, OUTPUT_DIR

DEMO = CONSTRAINT_SETS["v0.1-demo"]
MILLION = Decimal(1_000_000)
BILLION = 1_000_000_000


@pytest.fixture
def client(lake_session: Session, lake_root: Path) -> Iterator[TestClient]:
    run_batch(OUTPUT_DIR, session=lake_session, lake_root=lake_root)
    app = create_app()
    app.dependency_overrides[get_session] = lambda: lake_session
    with TestClient(app, headers={"X-Sentinel-Role": "analyst"}) as test_client:
        test_client.params = {"entity_id": "BQ-A"}  # type: ignore[assignment]
        yield test_client


def _bta(amount: int, **changes: Any) -> dict[str, Any]:
    return {
        "instrument_id": "BTA-DEMO-13S",
        "instrument_type": "BTA",
        "amount": str(amount),
        "rate_pct": "5.5",
        "tenor_days": 91,
        "fee_bps": "5",
        **changes,
    }


def _scenario(*placements: dict[str, Any], **changes: Any) -> dict[str, Any]:
    return {
        "scenario_id": "SCN-1",
        "as_of_date": DEFAULT_AS_OF.isoformat(),
        "available_liquidity": str(10 * BILLION),
        "forecast_horizon_days": 30,
        "proposed_investments": list(placements),
        "constraints_version": "v0.1-demo",
        **changes,
    }


def _simulate(client: TestClient, scenario: dict[str, Any]) -> ScenarioResult:
    response = client.post("/api/v1/scenarios/simulate", json=scenario)
    assert response.status_code == 200, response.text
    return ScenarioResult.model_validate(response.json())


def _brief(client: TestClient, scenario_id: str = "SCN-1") -> dict[str, Any]:
    response = client.get(f"/api/v1/decisions/{scenario_id}/brief")
    assert response.status_code == 200, response.text
    payload: dict[str, Any] = response.json()
    return payload


def _low_and_last(result: ScenarioResult) -> tuple[Decimal, Decimal]:
    values = [p.post_investment_liquidity / MILLION for p in result.liquidity_by_horizon]
    return min(values), values[-1]


# --- Résultats attendus par le ticket (montants en millions, frais de 5 pb compris)


@pytest.mark.parametrize(
    ("billions", "low_and_last", "codes"),
    [
        (0, ("2900", "3500"), []),
        (2, ("899", "1499"), []),
        (3, ("-101.5", "498.5"), ["MIN_LIQUIDITY_FLOOR"]),
        (4, ("-1102", "-502"), ["MIN_LIQUIDITY_FLOOR"]),
    ],
)
def test_expected_scenarios(
    client: TestClient, billions: int, low_and_last: tuple[str, str], codes: list[str]
) -> None:
    placements = [_bta(billions * BILLION)] if billions else []
    result = _simulate(client, _scenario(*placements))
    assert _low_and_last(result) == tuple(map(Decimal, low_and_last))
    assert [b.code for b in result.constraint_breaches] == codes
    assert all(b.severity == "breach" for b in result.constraint_breaches)


def test_result_explains_itself(client: TestClient) -> None:
    result = _simulate(client, _scenario(_bta(3 * BILLION)))
    assert result.constraint_breaches[0].message == (
        "Point bas de -102 M FCFA à J+25 (29/01/2027), sous le seuil de 500 M FCFA."
    )
    assert (
        "Comparé au scénario sans placement : liquidité résiduelle à J+30 de 499 M FCFA "
        "contre 3,5 Md FCFA." in result.assumptions
    )
    assert any(a.startswith("HYPOTHESE_DEMO") for a in result.assumptions)
    assert not any(a.startswith("SAISIE") for a in result.assumptions)


# --- Montant mobilisable


def test_placement_above_mobilizable_is_blocked_without_brief(client: TestClient) -> None:
    _simulate(client, _scenario(_bta(BILLION)))  # une fiche existe déjà pour ce scénario
    result = _simulate(client, _scenario(_bta(8 * BILLION)))  # 8 Md + 4 M de frais
    breach = result.constraint_breaches[0]
    assert (breach.code, breach.severity) == ("MAX_MOBILIZABLE_LIQUIDITY", "breach")
    assert breach.metric_value == 8004 * MILLION
    assert client.get("/api/v1/decisions/SCN-1/brief").status_code == 409


def test_mobilizable_never_exceeds_the_entered_liquidity(client: TestClient) -> None:
    result = _simulate(client, _scenario(_bta(6 * BILLION), available_liquidity=str(5 * BILLION)))
    assert result.constraint_breaches[0].threshold_value == 5 * BILLION


# --- Données publiées ou saisies


def test_entered_data_replaces_published_data_and_is_reported(client: TestClient) -> None:
    scenario = _scenario(
        _bta(BILLION, rate_pct="9"),
        _bta(BILLION, instrument_id="INCONNU"),
        available_liquidity=str(9 * BILLION),
        expected_flows=[],
    )
    result = _simulate(client, scenario)
    assert result.liquidity_by_horizon[-1].baseline_liquidity == 9 * BILLION
    entered = [a for a in result.assumptions if a.startswith("SAISIE")]
    assert len(entered) == 4
    assert "9,0 Md FCFA, au lieu de 10,0 Md FCFA" in entered[0]
    assert "BTA-DEMO-13S" in entered[2]
    assert "INCONNU absent" in entered[3]
    assert _brief(client)["data_sources"][1] == "Flux saisis dans le scénario (0)"


# --- Fiche de décision


def test_brief_compares_with_the_reference(client: TestClient) -> None:
    result = _simulate(client, _scenario(_bta(2 * BILLION)))
    brief = _brief(client)

    reference, proposed = brief["compared_options"]
    assert (reference["label"], proposed["label"]) == (
        "Sans placement",
        "2,0 Md FCFA en BTA 91 jours",
    )
    assert (reference["status"], proposed["status"]) == ("tenable", "tenable")
    assert proposed["lowest_date"] == "2027-01-29"
    assert Decimal(proposed["net_interest"]) == Decimal("27197580.25")
    assert Decimal(brief["impacts"]["lowest_liquidity_delta"]) == -2001 * MILLION
    assert Decimal(brief["impacts"]["residual_liquidity_delta"]) == -2001 * MILLION

    opening = brief["opening_situation"]
    net_needs = Decimal(opening["total_outflows"]) - Decimal(opening["total_inflows"])
    assert net_needs == 6500 * MILLION
    assert Decimal(opening["mobilizable_liquidity"]) == 8 * BILLION

    assert Decimal(brief["stress_test"]["max_supported_drop_pct"]) == Decimal("4.8")
    assert [p["below_floor"] for p in brief["stress_test"]["points"]] == [True, True, True]

    assert brief["brief_id"] == "DB-SCN-1"
    assert brief["status"] == "draft"
    assert brief["validator_id"] is None
    assert "données fictives" in brief["data_sources"][0]
    assert "(52 flux)" in brief["data_sources"][1]
    assert set(result.assumptions) < set(brief["assumptions"])
    assert any("ratio COBAC" in limit for limit in brief["limits"])


def test_brief_with_an_alert_stays_available(client: TestClient) -> None:
    """Seul le montant mobilisable bloque : un seuil franchi se discute, fiche à l'appui."""
    _simulate(client, _scenario(_bta(3 * BILLION)))
    brief = _brief(client)
    assert [b["code"] for b in brief["constraint_breaches"]] == ["MIN_LIQUIDITY_FLOOR"]
    assert brief["compared_options"][1]["status"] == "breach"
    assert Decimal(brief["stress_test"]["max_supported_drop_pct"]) == 0


def test_brief_without_placement_has_one_option(client: TestClient) -> None:
    _simulate(client, _scenario())
    brief = _brief(client)
    assert [option["label"] for option in brief["compared_options"]] == ["Sans placement"]
    assert Decimal(brief["impacts"]["lowest_liquidity_delta"]) == 0


def test_store_forgets_the_oldest_brief() -> None:
    store = BriefStore(max_size=2)
    for scenario_id in ("a", "b", "a", "c"):
        store.save(scenario_id, None)
    assert store.get("a") is None
    with pytest.raises(KeyError):
        store.get("b")


# --- Seuil


def _points(*values: str) -> list[HorizonLiquidityPoint]:
    return [
        HorizonLiquidityPoint(
            horizon_day=day,
            projected_date=DEFAULT_AS_OF + timedelta(days=day),
            baseline_liquidity=Decimal(0),
            post_investment_liquidity=Decimal(value) * MILLION,
            cumulative_needs=Decimal(0),
        )
        for day, value in enumerate(values)
    ]


@pytest.mark.parametrize(
    ("lowest", "severity"),
    [("499.99", "breach"), ("500", "warning"), ("599.99", "warning"), ("600", None)],
)
def test_floor_thresholds(lowest: str, severity: str | None) -> None:
    breach = check_liquidity_floor(_points("900", lowest, "900"), DEMO)
    assert (breach.severity if breach else None) == severity


def test_floor_message_gives_first_and_lowest_day() -> None:
    breach = check_liquidity_floor(_points("900", "400", "-0.2", "900"), DEMO)
    assert breach is not None
    assert "0 M FCFA à J+2" in breach.message
    assert "premier passage sous le seuil à J+1" in breach.message


@pytest.mark.parametrize(
    ("amount", "text"),
    [
        ("1500000000", "1,5 Md FCFA"),
        ("-101500000", "-102 M FCFA"),
        ("498500000", "499 M FCFA"),
        ("-200000", "0 M FCFA"),
    ],
)
def test_amount_wording(amount: str, text: str) -> None:
    assert fcfa(Decimal(amount)) == text


# --- Situation publiée


def test_situation_gives_the_cockpit_its_starting_point(client: TestClient) -> None:
    payload = client.get("/api/v1/treasury/situation").json()
    assert payload["position"]["as_of_date"] == DEFAULT_AS_OF.isoformat()
    assert payload["position"]["is_synthetic"] is True
    assert Decimal(payload["position"]["mobilizable_liquidity"]) == 8 * BILLION
    assert len(payload["instruments"]) == 3
    assert Decimal(payload["constraint_set"]["liquidity_floor"]) == 500 * MILLION
    projection = [HorizonLiquidityPoint.model_validate(p) for p in payload["projection"]]
    assert projection == _simulate(client, _scenario()).liquidity_by_horizon


def test_situation_on_request_and_when_absent(client: TestClient, lake_session: Session) -> None:
    url = "/api/v1/treasury/situation"
    assert len(client.get(url, params={"horizon_days": 7}).json()["projection"]) == 8
    assert client.get(url, params={"as_of_date": "2020-01-01"}).status_code == 404
    lake_session.execute(text("DELETE FROM gold.cash_position"))
    response = client.get(url)
    assert response.status_code == 404
    assert response.json()["detail"] == "Aucune position de trésorerie publiée"


# --- Refus


@pytest.mark.parametrize(
    ("changes", "status", "detail"),
    [
        ({"as_of_date": date(2020, 1, 1).isoformat()}, 404, "Aucune position"),
        ({"constraints_version": "v9"}, 422, "Version de contraintes inconnue"),
        (
            {
                "expected_flows": [
                    {
                        "flow_date": "2027-01-03",
                        "direction": "inflow",
                        "amount": "1",
                        "category": "x",
                    }
                ]
            },
            422,
            "Flux antérieur",
        ),
        ({"proposed_investments": [_bta(BILLION, rate_pct="400")]}, 422, ""),
        ({"proposed_investments": [_bta(10**30)]}, 422, "hors des limites"),
    ],
)
def test_refused_scenarios(
    client: TestClient, changes: dict[str, Any], status: int, detail: str
) -> None:
    response = client.post("/api/v1/scenarios/simulate", json=_scenario(**changes))
    assert response.status_code == status, response.text
    assert detail in response.json()["detail"]
    assert client.get("/api/v1/decisions/SCN-1/brief").status_code == 404


@pytest.mark.parametrize(
    ("role", "simulate", "read"),
    [
        (None, 401, 401),
        ("assistant_ro", 403, 403),
        ("data_engineer", 403, 403),
        ("admin", 403, 403),
        ("auditor", 403, 200),
        ("analyst", 200, 200),
        ("validator", 200, 200),
    ],
)
def test_access_by_role(client: TestClient, role: str | None, simulate: int, read: int) -> None:
    _simulate(client, _scenario())
    del client.headers["X-Sentinel-Role"]
    headers = {"X-Sentinel-Role": role} if role else {}
    response = client.post("/api/v1/scenarios/simulate", json=_scenario(), headers=headers)
    assert response.status_code == simulate
    assert client.get("/api/v1/decisions/SCN-1/brief", headers=headers).status_code == read
    assert client.get("/api/v1/treasury/situation", headers=headers).status_code == read


def test_unreachable_database_answers_503() -> None:
    settings = Settings(database_url="postgresql+psycopg2://x:secret@127.0.0.1:1/x")
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    response = TestClient(app).post(
        "/api/v1/scenarios/simulate", json=_scenario(), headers={"X-Sentinel-Role": "analyst"}
    )
    assert response.status_code == 503
    assert "secret" not in response.text
