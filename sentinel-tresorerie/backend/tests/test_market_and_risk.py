"""Tests du ticket T9 : données de marché réelles, contreparties et créances fictives."""

import shutil
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.database import get_session
from backend.app.main import create_app
from backend.app.market import build_market_view
from backend.app.market.repository import MarketObservation
from pipeline.lake.catalog import CATALOG
from pipeline.lake.gold_build import GoldConsistencyError
from pipeline.lake.gold_models import CounterpartyGold, ExposureGold
from pipeline.lake.run_batch import MARKET_SOURCE, BatchRejectedError, run_batch
from scripts.generate_synthetic_data import OUTPUT_DIR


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


# --- Séparation du réel et du fictif ---------------------------------------------------


def test_market_files_are_real_sourced_and_kept_apart(client: TestClient) -> None:
    market = [name for name, entry in CATALOG.items() if entry.classification == "publique"]
    assert market == ["market_observation", "market_auction"]
    for name in market:
        assert (MARKET_SOURCE / f"{name}.csv").is_file()
        assert not (OUTPUT_DIR / f"{name}.csv").exists()
    view = _get(client, "/market/overview")
    rows = [result["auction"] for result in view["auctions"]]
    rows += [point for curve in view["curves"] for point in curve["points"]]
    rows += view["money_rates"] + view["outstanding"] + view["holder_shares"]
    assert len(rows) > 50
    for row in rows:
        assert row["is_synthetic"] is False
        assert row["source_url"].startswith("https://") and row["source_name"]
        assert date.fromisoformat(row["retrieved_on"]) == date(2026, 12, 30)


@pytest.mark.parametrize(
    ("dataset", "before", "after"),
    [
        ("market_observation", ",false", ",true"),  # du réel présenté comme fictif
        ("market_observation", "https://", "ftp://"),
        ("market_auction", ",15000000000,,6.5", ",illisible,,6.5"),
    ],
)
def test_invalid_market_line_blocks_publication(
    lake_session: Session, lake_root: Path, tmp_path: Path, dataset: str, before: str, after: str
) -> None:
    market_dir = tmp_path / "marche"
    shutil.copytree(MARKET_SOURCE, market_dir)
    path = market_dir / f"{dataset}.csv"
    content = path.read_text(encoding="utf-8")
    assert before in content
    path.write_text(content.replace(before, after, 1), encoding="utf-8")
    with pytest.raises(BatchRejectedError, match=dataset):
        run_batch(OUTPUT_DIR, session=lake_session, lake_root=lake_root, market_dir=market_dir)


@pytest.mark.parametrize(
    ("before", "after", "message"),
    [
        (",CP-ENT-5,", ",CP-ABSENTE,", "sans contrepartie connue"),
        ("ENG-20270104-001,BQ-A,", "ENG-20270104-001,BQ-Z,", "sans position au même arrêté"),
    ],
)
def test_detached_exposure_blocks_publication(
    lake_session: Session, lake_root: Path, tmp_path: Path, before: str, after: str, message: str
) -> None:
    source = tmp_path / "source"
    shutil.copytree(OUTPUT_DIR, source)
    path = source / "treasury_exposure.csv"
    path.write_text(path.read_text(encoding="utf-8").replace(before, after, 1), encoding="utf-8")
    with pytest.raises(GoldConsistencyError, match=message):
        run_batch(source, session=lake_session, lake_root=lake_root)
    assert lake_session.query(ExposureGold).count() == 0
    assert lake_session.query(CounterpartyGold).count() == 0


# --- Marché ----------------------------------------------------------------------------


def test_curves_show_published_values_and_their_slope(client: TestClient) -> None:
    curves = {curve["country"]: curve for curve in _get(client, "/market/overview")["curves"]}
    assert set(curves) == {"Cameroun", "Congo", "Gabon"}
    slopes = {country: Decimal(curve["slope_pct"]) for country, curve in curves.items()}
    # 9,62 - 8,18 ; 13,43 - 9,59 ; 7,15 - 9,26 : la courbe gabonaise est inversée.
    assert slopes == {
        "Cameroun": Decimal("1.44"),
        "Congo": Decimal("3.84"),
        "Gabon": Decimal("-2.11"),
    }
    for curve in curves.values():
        tenors = [point["tenor_days"] for point in curve["points"]]
        assert tenors == sorted(tenors) and len(tenors) == 14


def test_auctions_never_turn_an_unpublished_amount_into_zero(client: TestClient) -> None:
    results = _get(client, "/market/overview")["auctions"]
    dates = [result["auction"]["auction_date"] for result in results]
    assert dates == sorted(dates, reverse=True)
    by_id = {result["auction"]["auction_id"]: result for result in results}
    cameroon = by_id["CA-2026-11-30-BTA-03"]
    assert Decimal(cameroon["bid_pct"]) == Decimal("56.8")  # 14,2 / 25
    assert Decimal(cameroon["awarded_pct"]) == Decimal("56.0")  # 14 / 25
    unpublished = by_id["GA-2026-11-25-BTA-01"]
    assert unpublished["auction"]["amount_awarded"] is None and unpublished["awarded_pct"] is None
    failed = by_id["GA-2026-12-02-BTA-04"]
    assert Decimal(failed["awarded_pct"]) == 0 and failed["bid_pct"] is None


def test_secondary_market_is_the_difference_of_two_cumulated_totals(client: TestClient) -> None:
    volumes = _get(client, "/market/overview")["secondary_volumes"]
    assert [(v["item"], Decimal(v["since_previous"])) for v in volumes] == [
        ("achats_ventes", Decimal("971.0")),
        ("pensions_livrees", Decimal("2665.3")),
        ("transferts_franco", Decimal("2378.1")),
    ]


def _observation(series: str, period_end: date, value: str, **fields: Any) -> MarketObservation:
    return MarketObservation.model_validate(
        {
            "series": series,
            "country": "X",
            "item": "i",
            "rank": 1,
            "tenor_days": None,
            "period_end": period_end,
            "value": value,
            "unit": "pct",
            "source_name": "s",
            "source_url": "https://exemple.test",
            "retrieved_on": period_end,
            "is_synthetic": False,
            **fields,
        }
    )


def test_a_newer_publication_replaces_the_older_one() -> None:
    old, new = date(2026, 7, 31), date(2026, 9, 30)
    view = build_market_view(
        [
            _observation("money_rate", new, "4.5"),
            _observation("money_rate", old, "4.75"),
            _observation("yield_curve", old, "6", item="1 an", tenor_days=365),
            _observation("yield_curve", old, "9", item="10 ans", tenor_days=3652, rank=2),
            _observation("yield_curve", new, "7", item="1 an", tenor_days=365),
        ],
        [],
    )
    assert [row.value for row in view.money_rates] == [Decimal("4.5")]
    # Le 10 ans de juillet ne complète pas la courbe de septembre.
    assert [point.value for point in view.curves[0].points] == [Decimal(7)]
    assert view.curves[0].slope_pct is None


def test_cumulated_volumes_are_not_compared_across_years() -> None:
    view = build_market_view(
        [
            _observation("secondary_volume", date(2026, 12, 31), "900"),
            _observation("secondary_volume", date(2027, 1, 31), "50"),
        ],
        [],
    )
    assert view.secondary_volumes[0].previous is None
    assert view.secondary_volumes[0].since_previous is None


# --- Accès ---


@pytest.mark.parametrize("path", ["/risk/exposures", "/risk/norms", "/market/overview"])
def test_new_endpoints_are_read_only_views_for_business_roles(
    client: TestClient, path: str
) -> None:
    for role, expected in (("auditor", 200), ("validator", 200), ("data_engineer", 403)):
        response = client.get(f"/api/v1{path}", headers={"X-Sentinel-Role": role})
        assert response.status_code == expected


def test_risk_view_of_an_unknown_date(client: TestClient) -> None:
    assert client.get("/api/v1/risk/exposures?as_of_date=2020-01-01").status_code == 404
