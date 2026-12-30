"""Normes COBAC et BEAC : chaque attendu est calculé à la main (ticket T10)."""

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.app.core.database import get_session
from backend.app.data_hub import CashFlow, CashPosition
from backend.app.decision import ACTIVE_CONSTRAINT_SET
from backend.app.main import create_app
from backend.app.risk import NormsView, RiskView, build_norms_view, build_risk_view
from backend.app.risk.norms import judge
from backend.app.risk.report import required_provision
from backend.app.risk.repository import Counterparty, Exposure, RegulatoryBalance
from backend.app.risk.rules import RULES
from pipeline.lake.gold_models import RegulatoryBalanceGold
from pipeline.lake.run_batch import run_batch
from scripts.generate_synthetic_data import OUTPUT_DIR

AS_OF = date(2027, 1, 4)
MILLION = Decimal(1_000_000)
KINDS = {"ETAT": "sovereign", "BANQUE": "bank", "ENT": "corporate", "CLIENTS": "retail"}
COUNTERPARTIES = [
    Counterparty.model_validate(
        {
            "counterparty_id": code,
            "counterparty_name": code,
            "counterparty_type": kind,
            "country": "X",
            "is_synthetic": True,
        }
    )
    for code, kind in KINDS.items()
]


def _position(millions: int) -> CashPosition:
    return CashPosition(
        position_id="A",
        entity_id="A",
        as_of_date=AS_OF,
        currency="XAF",
        available_liquidity=millions * MILLION,
        mobilizable_liquidity=millions * MILLION,
        source_dataset="A",
        is_synthetic=True,
    )


def _balance(**changes: int) -> RegulatoryBalance:
    items = {
        "net_own_funds": 1_000,
        "risk_weighted_assets": 5_000,
        "sight_deposits": 4_000,
        "savings_deposits": 1_000,
        "term_deposits": 2_000,
        "term_deposits_under_1m": 400,
        "central_bank_drawing_rights": 300,
        "customer_loans_due_under_1m": 200,
        "customer_debit_accounts": 500,
        "off_balance_commitments": 1_000,
        "long_term_resources": 600,
        "long_term_uses": 1_000,
        "reserve_average_balance": 405,
        **changes,
    }
    return RegulatoryBalance.model_validate(
        {
            "balance_id": "B",
            "entity_id": "A",
            "as_of_date": AS_OF,
            "is_synthetic": True,
            **{name: amount * MILLION for name, amount in items.items()},
        }
    )


def _exposure(code: str, millions: int, *, days: int = 0, **fields: Any) -> Exposure:
    products = {"ETAT": "government_security", "BANQUE": "interbank_loan"}
    return Exposure.model_validate(
        {
            "exposure_id": f"{code}-{millions}-{days}",
            "entity_id": "A",
            "counterparty_id": code,
            "as_of_date": AS_OF,
            "product": products.get(code, "customer_loan"),
            "amount": millions * MILLION,
            "days_past_due": days,
            "provision_amount": Decimal(0),
            "guarantee": "none",
            "is_synthetic": True,
            **fields,
        }
    )


def _norms(
    balance: RegulatoryBalance | None = None, exposures: list[Exposure] | None = None
) -> NormsView:
    return build_norms_view(
        [_position(1_000)], {"A": balance or _balance()}, exposures or [], COUNTERPARTIES
    )


def _risk(exposures: list[Exposure], flows: list[CashFlow] | None = None) -> RiskView:
    return build_risk_view(
        COUNTERPARTIES,
        exposures,
        [_position(1_000)],
        {"A": _balance()},
        {"A": flows or []},
        ACTIVE_CONSTRAINT_SET,
        10,
    )


def _result(view: NormsView, code: str) -> tuple[Decimal, str, Decimal]:
    found = next(r for r in view.banks[0].results if r.code == code)
    return found.value_pct, found.status, found.margin / MILLION


# --- Normes ----------------------------------------------------------------------------


def test_every_norm_on_a_hand_computed_balance() -> None:
    view = _norms()
    # Ressources : 1000 + 300 + 0,75 x 200 + 0,10 x 500 = 1500.
    # Besoins : 0,25 x 4000 + 0,50 x 400 + 0,10 x 1000 + 0,02 x 1000 = 1320.
    assert _result(view, "LIQUIDITY_RATIO") == (Decimal("113.6"), "near", 180)
    # Réserves : 6,5 % x (4000 + 1000) + 4 % x 2000 = 405.
    assert _result(view, "RESERVE_REQUIREMENT") == (Decimal("100.0"), "met", 0)
    assert _result(view, "TRANSFORMATION") == (Decimal("60.0"), "met", 100)
    assert _result(view, "RISK_COVERAGE") == (Decimal("20.0"), "met", 475)
    assert _result(view, "SINGLE_EXPOSURE") == (Decimal("0.0"), "met", 250)
    assert [rule.code for rule in view.rules] == [r.code for r in view.banks[0].results]


def test_missing_reserves_are_measured() -> None:
    view = _norms(_balance(reserve_average_balance=400))
    assert _result(view, "RESERVE_REQUIREMENT") == (Decimal("98.8"), "breach", -5)


@pytest.mark.parametrize(
    ("code", "value", "base", "status"),
    [
        ("LIQUIDITY_RATIO", "99.999", "100", "breach"),  # s'affiche 100,0 % mais reste en défaut
        ("LIQUIDITY_RATIO", "100", "100", "near"),
        ("LIQUIDITY_RATIO", "120", "100", "met"),
        ("SINGLE_EXPOSURE", "19.99", "100", "met"),
        ("SINGLE_EXPOSURE", "20", "100", "near"),
        ("SINGLE_EXPOSURE", "25", "100", "near"),
        ("SINGLE_EXPOSURE", "25.001", "100", "breach"),
    ],
)
def test_status_is_judged_on_exact_amounts(code: Any, value: str, base: str, status: str) -> None:
    assert judge(code, Decimal(value), Decimal(base)).status == status


def test_only_clients_above_ten_percent_count_as_large_exposures() -> None:
    view = _norms(
        exposures=[
            _exposure("ENT", 150),
            _exposure("ENT", 60),  # même client : 210 au total
            _exposure("BANQUE", 100),  # 10 % pile : pas un grand risque
            _exposure("ETAT", 4_000),
            _exposure("CLIENTS", 9_000),
        ]
    )
    assert _result(view, "SINGLE_EXPOSURE") == (Decimal("21.0"), "near", 40)
    assert _result(view, "LARGE_EXPOSURES") == (Decimal("21.0"), "met", 7_790)
    assert view.banks[0].sovereign_pct == 400


def test_each_rule_names_its_text_and_source() -> None:
    assert len({rule.code for rule in RULES}) == len(RULES)
    for rule in RULES:
        assert rule.reference and rule.source_url.startswith("https://")


# --- Contreparties ---------------------------------------------------------------------


def test_limit_is_a_quarter_of_the_bank_own_funds() -> None:
    view = _risk([_exposure("ENT", 260), _exposure("ETAT", 5_000), _exposure("CLIENTS", 900)])
    assert view.single_exposure_limits == {"A": 250 * MILLION}
    by_id = {item.counterparty.counterparty_id: item for item in view.counterparties}
    assert (by_id["ENT"].status, by_id["ENT"].excess) == ("breach", 10 * MILLION)
    # Un État n'est jamais déclaré conforme : les textes lus ne tranchent pas.
    assert (by_id["ETAT"].status, by_id["ETAT"].excess) == ("to_confirm", 0)
    assert by_id["ETAT"].worst_own_funds_pct == 500
    assert by_id["CLIENTS"].status == "no_limit"


# --- Créances --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("days", "loan_class"),
    [(0, "performing"), (1, "overdue"), (90, "overdue"), (91, "doubtful")],
)
def test_loan_classes(days: int, loan_class: str) -> None:
    book = _risk([_exposure("CLIENTS", 10, days=days)]).group_loans
    assert [c.loan_class for c in book.classes if c.amount] == [loan_class]


def test_one_doubtful_loan_makes_the_whole_client_doubtful() -> None:
    loans = [_exposure("ENT", 80), _exposure("ENT", 20, days=120)]
    assert _risk(loans).group_loans.doubtful_pct == 100
    pooled = [_exposure("CLIENTS", 80), _exposure("CLIENTS", 20, days=120)]
    assert _risk(pooled).group_loans.doubtful_pct == 20


@pytest.mark.parametrize(
    ("as_of", "days", "guarantee", "expected"),
    [
        (date(2027, 1, 4), 90, "none", 0),
        (date(2027, 1, 4), 91, "none", 0),  # déclassée en 2027 : pas encore de clôture
        (date(2027, 1, 4), 95, "none", 50),  # déclassée le 31/12/2026, jour de la clôture
        (date(2027, 1, 4), 150, "none", 50),
        (date(2027, 1, 4), 150, "types_3_5", 25),
        (date(2027, 1, 4), 150, "types_1_2", 0),
        (date(2028, 1, 4), 515, "none", 100),
        (date(2028, 1, 4), 515, "types_3_5", 75),
        (date(2030, 1, 4), 1_246, "types_3_5", 100),
        (date(2026, 12, 31), 100, "none", 50),
    ],
)
def test_minimum_provision_grows_at_each_year_end(
    as_of: date, days: int, guarantee: str, expected: int
) -> None:
    loan = _exposure("ENT", 100, days=days, as_of_date=as_of, guarantee=guarantee)
    assert required_provision(loan, days) == expected * MILLION


def test_a_provision_surplus_never_hides_a_shortfall() -> None:
    book = _risk(
        [
            _exposure("CLIENTS", 100, days=150, provision_amount=90 * MILLION),
            _exposure("CLIENTS", 60, days=140, provision_amount=20 * MILLION),
            _exposure("CLIENTS", 40, days=30, provision_amount=40 * MILLION),
        ]
    ).group_loans
    assert book.distressed_amount == 200 * MILLION
    assert book.required_provisions == 80 * MILLION
    assert book.doubtful_provisions == 110 * MILLION
    assert book.provision_gap == 10 * MILLION


def _flow(day: int, millions: int, direction: str, category: str) -> CashFlow:
    return CashFlow.model_validate(
        {
            "flow_id": f"{day}-{category}",
            "flow_date": date(2027, 1, 4 + day),
            "direction": direction,
            "amount": millions * MILLION,
            "currency": "XAF",
            "category": category,
            "certainty": "contractual",
            "source_dataset": "A",
            "is_synthetic": True,
        }
    )


def test_unpaid_repayments_lower_the_lowest_point() -> None:
    flows = [
        _flow(2, 200, "inflow", "remboursement_credits"),
        _flow(5, 600, "outflow", "impots_et_taxes"),
    ]
    risk = _risk([_exposure("ENT", 5)], flows).repayment_risks[0]
    assert risk.expected_repayments == 200 * MILLION
    assert (risk.lowest_liquidity, risk.status) == (600 * MILLION, "tenable")
    assert (risk.lowest_if_unpaid, risk.status_if_unpaid) == (400 * MILLION, "breach")
    assert risk.lowest_if_unpaid_date == date(2027, 1, 9)


def test_dates_are_never_mixed() -> None:
    old = _exposure("ENT", 5, as_of_date=date(2026, 12, 7))
    with pytest.raises(ValueError, match="une seule date"):
        _risk([old])
    with pytest.raises(ValueError, match="partager une date"):
        _norms(exposures=[old])


# --- Parcours complet ------------------------------------------------------------------


@pytest.fixture
def client(lake_session: Session, lake_root: Path) -> Iterator[TestClient]:
    run_batch(OUTPUT_DIR, session=lake_session, lake_root=lake_root)
    app = create_app()
    app.dependency_overrides[get_session] = lambda: lake_session
    with TestClient(app, headers={"X-Sentinel-Role": "analyst"}) as test_client:
        yield test_client


def test_demo_norms(client: TestClient) -> None:
    view = client.get("/api/v1/risk/norms").json()
    found = {
        bank["entity_id"]: {r["code"]: (r["value_pct"], r["status"]) for r in bank["results"]}
        for bank in view["banks"]
    }
    # Banque C : (6500 + 500 + 600 + 300) / (6500 + 1500 + 800 + 60) = 7900 / 8860.
    assert found["BQ-C"]["LIQUIDITY_RATIO"] == ("89.2", "breach")
    assert found["BQ-C"]["RESERVE_REQUIREMENT"][1] == "breach"
    assert found["BQ-C"]["SINGLE_EXPOSURE"] == ("30.4", "breach")  # 1400 / 4600
    for code in ("BQ-A", "BQ-B", "BQ-D"):
        assert all(status != "breach" for _, status in found[code].values()), code


def test_demo_risk_view(client: TestClient) -> None:
    view = client.get("/api/v1/risk/exposures").json()
    amounts = [Decimal(item["amount"]) for item in view["counterparties"]]
    assert amounts == sorted(amounts, reverse=True)
    assert sum(amounts) == Decimal(view["total_exposure"]) == 285_850 * MILLION
    over = [
        i["counterparty"]["counterparty_id"]
        for i in view["counterparties"]
        if i["status"] == "breach"
    ]
    assert over == ["CP-ENT-2"]
    for field in ("total", "distressed_amount", "required_provisions", "provision_gap"):
        by_bank = sum(Decimal(book[field]) for book in view["entity_loans"])
        assert by_bank == Decimal(view["group_loans"][field])
    # Banque C : 50 % de 1500 exigés, 600 constitués. L'entreprise garantie est couverte.
    assert Decimal(view["group_loans"]["provision_gap"]) == 150 * MILLION
    chad = next(r for r in view["repayment_risks"] if r["entity_id"] == "BQ-D")
    assert (chad["status"], chad["status_if_unpaid"]) == ("warning", "breach")


def test_a_bank_without_balance_is_reported(client: TestClient, lake_session: Session) -> None:
    lake_session.execute(
        delete(RegulatoryBalanceGold).where(RegulatoryBalanceGold.entity_id == "BQ-B")
    )
    for path in ("/risk/norms", "/risk/exposures"):
        response = client.get(f"/api/v1{path}")
        assert response.status_code == 404 and "BQ-B" in response.json()["detail"]
