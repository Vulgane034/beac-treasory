"""Tests du ticket T8 : vision groupe et analyse des flux."""

import csv
from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.core.database import get_session
from backend.app.data_hub import CashFlow, CashPosition, GroupEntity, build_flow_report
from backend.app.decision import ACTIVE_CONSTRAINT_SET, GroupView, build_group_view
from backend.app.main import create_app
from pipeline.lake.run_batch import run_batch
from scripts.generate_synthetic_data import OUTPUT_DIR

AS_OF = date(2027, 1, 4)
MILLION = Decimal(1_000_000)


@pytest.fixture
def client(lake_session: Session, lake_root: Path) -> Iterator[TestClient]:
    run_batch(OUTPUT_DIR, session=lake_session, lake_root=lake_root)
    app = create_app()
    app.dependency_overrides[get_session] = lambda: lake_session
    with TestClient(app, headers={"X-Sentinel-Role": "analyst"}) as test_client:
        yield test_client


def _get(client: TestClient, path: str, **params: Any) -> Any:
    response = client.get(f"/api/v1{path}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _entity(code: str) -> GroupEntity:
    return GroupEntity(entity_id=code, entity_name=code, country="X", is_synthetic=True)


def _position(code: str, millions: int, as_of: date = AS_OF) -> CashPosition:
    return CashPosition(
        position_id=code,
        entity_id=code,
        as_of_date=as_of,
        currency="XAF",
        available_liquidity=millions * MILLION,
        mobilizable_liquidity=millions * MILLION,
        source_dataset=code,
        is_synthetic=True,
    )


def _flow(day: int, millions: int, certainty: str = "contractual", nature: str = "x") -> CashFlow:
    return CashFlow.model_validate(
        {
            "flow_id": f"{day}/{millions}/{nature}",
            "flow_date": AS_OF + timedelta(days=day),
            "direction": "inflow" if millions > 0 else "outflow",
            "amount": abs(millions) * MILLION,
            "currency": "XAF",
            "category": nature,
            "certainty": certainty,
            "source_dataset": "s",
            "is_synthetic": True,
        }
    )


# --- Vision groupe, cas calculés à la main


def test_a_comfortable_total_never_hides_a_short_bank() -> None:
    """R : 5 000 sans flux. T : 1 000, sort 900 à J+1, rentre 700 à J+2, donc 100 au plus bas."""
    view = build_group_view(
        [_entity("R"), _entity("T")],
        [_position("R", 5000), _position("T", 1000)],
        {"R": [], "T": [_flow(1, -900), _flow(2, 700)]},
        ACTIVE_CONSTRAINT_SET,
        3,
    )
    assert [day.liquidity / MILLION for day in view.projection] == [6000, 5100, 5800, 5800]
    assert (view.lowest_liquidity, view.lowest_date) == (5100 * MILLION, AS_OF + timedelta(days=1))
    assert (view.total_inflows, view.total_outflows) == (700 * MILLION, 900 * MILLION)

    rich, tight = view.entities
    assert (rich.status, rich.message, rich.first_day_below_floor) == ("tenable", None, None)
    assert rich.margin_to_floor == 4500 * MILLION
    assert tight.status == "breach"
    assert tight.margin_to_floor == -400 * MILLION
    assert tight.first_day_below_floor == AS_OF + timedelta(days=1)
    assert view.total_shortfall == 400 * MILLION


def test_an_entity_without_position_is_reported_not_counted_as_zero() -> None:
    view = build_group_view(
        [_entity("R"), _entity("ABSENTE")],
        [_position("R", 5000)],
        {"R": []},
        ACTIVE_CONSTRAINT_SET,
        3,
    )
    assert [e.entity.entity_id for e in view.entities] == ["R"]
    assert [e.entity_id for e in view.missing_entities] == ["ABSENTE"]


def test_positions_at_different_dates_are_never_added() -> None:
    with pytest.raises(ValueError, match="une seule date"):
        build_group_view(
            [_entity("R"), _entity("T")],
            [_position("R", 1), _position("T", 1, AS_OF + timedelta(days=1))],
            {"R": [], "T": []},
            ACTIVE_CONSTRAINT_SET,
            3,
        )


# --- Vision groupe, par l'API


def test_group_view_of_the_demo(client: TestClient) -> None:
    view = GroupView.model_validate(_get(client, "/treasury/group"))
    assert view.available_liquidity == 48_500 * MILLION
    assert view.mobilizable_liquidity == 38_000 * MILLION
    assert view.lowest_liquidity == 26_199 * MILLION
    assert [
        (e.entity.entity_id, e.status, e.lowest_liquidity / MILLION, e.lowest_date.day)
        for e in view.entities
    ] == [
        ("BQ-A", "tenable", 2900, 29),
        ("BQ-B", "tenable", 21_500, 22),
        ("BQ-C", "breach", -800, 21),
        ("BQ-D", "warning", 550, 26),
    ]
    assert view.total_shortfall == 1300 * MILLION
    assert view.missing_entities == []


def test_group_view_agrees_with_each_bank_alone(client: TestClient) -> None:
    view = _get(client, "/treasury/group")
    for summary in view["entities"]:
        alone = _get(client, "/treasury/situation", entity_id=summary["entity"]["entity_id"])
        assert [Decimal(day["liquidity"]) for day in summary["projection"]] == [
            Decimal(point["baseline_liquidity"]) for point in alone["projection"]
        ]


def test_a_missing_position_is_visible_in_the_api(
    client: TestClient, lake_session: Session
) -> None:
    lake_session.execute(text("DELETE FROM gold.cash_position WHERE entity_id = 'BQ-D'"))
    view = _get(client, "/treasury/group")
    assert [e["entity_id"] for e in view["missing_entities"]] == ["BQ-D"]
    assert Decimal(view["available_liquidity"]) == 44_500 * MILLION


def test_a_bank_must_be_named_as_soon_as_there_are_several(client: TestClient) -> None:
    response = client.get("/api/v1/treasury/situation")
    assert response.status_code == 422
    assert "BQ-A, BQ-B, BQ-C, BQ-D" in response.json()["detail"]
    scenario = {
        "scenario_id": "S",
        "as_of_date": AS_OF.isoformat(),
        "available_liquidity": "6500000000",
        "forecast_horizon_days": 30,
        "constraints_version": "v0.1-demo",
    }
    assert client.post("/api/v1/scenarios/simulate", json=scenario).status_code == 422
    done = client.post(
        "/api/v1/scenarios/simulate", json=scenario, params={"entity_id": "BQ-C"}
    ).json()
    assert [b["code"] for b in done["constraint_breaches"]] == ["MIN_LIQUIDITY_FLOOR"]
    assert _get(client, "/decisions/S/brief")["entity_id"] == "BQ-C"
    unknown = client.get("/api/v1/treasury/flows", params={"entity_id": "BQ-Z"})
    assert unknown.status_code == 404


# --- Flux


def test_flow_report_by_hand() -> None:
    report = build_flow_report(
        {
            "R": [_flow(0, 30, "behavioral", "clients"), _flow(1, -50, nature="impots")],
            "T": [_flow(1, -30, nature="prets"), _flow(1, -15), _flow(2, -5), _flow(2, 10)],
        },
        AS_OF,
        2,
    )
    assert (report.total_inflows, report.total_outflows) == (40 * MILLION, 100 * MILLION)
    assert [(d.inflows / MILLION, d.outflows / MILLION) for d in report.daily] == [
        (30, 0),
        (0, 95),
        (10, 5),
    ]
    assert [(c.category, c.direction, c.share_pct) for c in report.categories] == [
        ("impots", "outflow", Decimal("50.0")),
        ("clients", "inflow", Decimal("75.0")),
        ("prets", "outflow", Decimal("30.0")),
        ("x", "outflow", Decimal("20.0")),
        ("x", "inflow", Decimal("25.0")),
    ]
    assert [(m.entity_id, m.amount / MILLION) for m in report.maturities] == [
        ("R", 50),
        ("T", 30),
        ("T", 15),
        ("T", 10),
        ("T", 5),
    ]
    assert report.outflow_concentration_pct == Decimal("95.0")


def test_flow_report_without_flow() -> None:
    report = build_flow_report({"R": []}, AS_OF, 1)
    assert report.categories == []
    assert report.outflow_concentration_pct is None


def test_flow_report_matches_the_versioned_file(client: TestClient) -> None:
    with (OUTPUT_DIR / "treasury_cash_flow.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    outflows = sum(Decimal(row["amount"]) for row in rows if row["direction"] == "outflow")
    group = _get(client, "/treasury/flows")
    assert Decimal(group["total_outflows"]) == outflows
    assert len(group["maturities"]) == sum(row["certainty"] == "contractual" for row in rows)

    banks = [_get(client, "/treasury/flows", entity_id=f"BQ-{code}") for code in "ABCD"]
    assert sum(Decimal(bank["total_outflows"]) for bank in banks) == outflows
    assert {m["entity_id"] for m in banks[2]["maturities"]} == {"BQ-C"}


@pytest.mark.parametrize("path", ["/treasury/group", "/treasury/flows"])
def test_group_access_by_role(client: TestClient, path: str) -> None:
    for role, status in (("auditor", 200), ("validator", 200), ("assistant_ro", 403)):
        headers = {"X-Sentinel-Role": role}
        assert client.get(f"/api/v1{path}", headers=headers).status_code == status
