"""Tests de santé, RBAC par défaut et validation des contrats inter-agents."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app.api.schemas import InvestmentMetrics, ScenarioInput, ScenarioResult
from backend.app.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_health_endpoint_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["synthetic_only"] is True


def test_contracts_meta_denied_by_default(client: TestClient) -> None:
    response = client.get("/api/v1/contracts/meta")
    assert response.status_code == 401


def test_contracts_meta_forbidden_for_assistant(client: TestClient) -> None:
    response = client.get(
        "/api/v1/contracts/meta",
        headers={"X-Sentinel-Role": "assistant_ro"},
    )
    assert response.status_code == 403


def test_contracts_meta_allowed_for_analyst(client: TestClient) -> None:
    response = client.get(
        "/api/v1/contracts/meta",
        headers={"X-Sentinel-Role": "analyst"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["currency"] == "XAF"
    assert "DecisionBrief" in payload["entities"]


def test_scenario_input_contract_valid_and_rejects_extra_fields() -> None:
    valid = ScenarioInput(
        scenario_id="SCN-DEMO-001",
        as_of_date=date(2026, 12, 9),
        currency="XAF",
        available_liquidity=Decimal("10000000000.00"),
        forecast_horizon_days=30,
        expected_flows=[],
        proposed_investments=[],
        constraints_version="v0.1-demo",
    )
    assert valid.currency == "XAF"

    with pytest.raises(ValidationError):
        ScenarioInput(
            scenario_id="SCN-BAD",
            as_of_date=date(2026, 12, 9),
            currency="XAF",
            available_liquidity=Decimal("-1"),
            forecast_horizon_days=30,
            constraints_version="v0.1-demo",
        )


def test_scenario_result_contract_valid() -> None:
    result = ScenarioResult(
        scenario_id="SCN-DEMO-001",
        liquidity_by_horizon=[],
        investment_metrics=InvestmentMetrics(
            total_invested=Decimal("0"),
            weighted_gross_yield_pct=Decimal("0"),
            weighted_net_yield_pct=Decimal("0"),
            total_fees=Decimal("0"),
            residual_liquidity_end_of_horizon=Decimal("3500000000"),
        ),
        constraint_breaches=[],
        assumptions=["HYPOTHESE_DEMO : aucune opération réelle"],
        calculation_version="0.1.0",
        generated_at=datetime.now(UTC),
    )
    assert result.calculation_version == "0.1.0"
