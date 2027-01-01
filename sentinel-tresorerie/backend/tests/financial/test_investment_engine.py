"""Tests des tickets T2 et T2b. Valeurs attendues calculées à la main (voir commentaires)."""

from datetime import date
from decimal import Decimal

import pytest

from backend.app.api.schemas import ProposedInvestmentItem
from backend.app.investment import ASSUMPTIONS, aggregate_investments, price_investment

VALUE_DATE = date(2027, 1, 4)


def _item(
    amount: str, rate: str, tenor: int, fee: str = "0", kind: str = "BTA"
) -> ProposedInvestmentItem:
    return ProposedInvestmentItem.model_validate(
        {
            "instrument_id": f"{kind}-TEST",
            "instrument_type": kind,
            "amount": amount,
            "rate_pct": rate,
            "tenor_days": tenor,
            "fee_bps": fee,
        }
    )


def _flows(item: ProposedInvestmentItem, value_date: date = VALUE_DATE) -> list[tuple[int, str]]:
    return [(f.day, str(f.amount)) for f in price_investment(item, value_date).cash_flows]


def _near(value: Decimal, expected: str) -> bool:
    return value.quantize(Decimal("0.0001")) == Decimal(expected)


def test_bta_interest_is_deducted_upfront_from_the_nominal() -> None:
    # Nominal 1 Md à 6 % sur 180 j : versé 1 Md x (1 - 6 % x 180/360) = 970 M, reçu 1 Md.
    leg = price_investment(_item("970000000", "6", 180), VALUE_DATE)
    assert leg.cash_flows[-1].amount == Decimal("1000000000.00")
    assert leg.gross_interest == Decimal("30000000.00")
    # (1000/970) ^ (365/180) - 1 = 6,3712 %
    assert _near(leg.gross_yield_pct, "6.3712")


def test_reference_case_bta_13_weeks() -> None:
    # 4 Md / (1 - 5,5 % x 91/360) = 4 056 395 160,50 ; frais 0,05 % = 2 000 000 payés à J0
    leg = price_investment(_item("4000000000", "5.5", 91, "5"), VALUE_DATE)
    assert _flows(_item("4000000000", "5.5", 91, "5")) == [
        (0, "-4002000000.00"),
        (91, "4056395160.50"),
    ]
    assert leg.net_interest == Decimal("54395160.50")


def test_reference_case_ota_2_years_pays_a_coupon_each_year() -> None:
    # 2028 est bissextile : 366 j jusqu'au second coupon, mais un coupon plein à chaque fois.
    item = _item("1000000000", "7.5", 731, kind="OTA")
    assert _flows(item) == [
        (0, "-1000000000.00"),
        (365, "75000000.00"),
        (731, "1075000000.00"),
    ]
    leg = price_investment(item, VALUE_DATE)
    assert leg.gross_interest == Decimal("150000000.00")
    # Au pair, le rendement est le taux du coupon (écart infime dû au 366e jour).
    assert abs(leg.gross_yield_pct - Decimal("7.5")) < Decimal("0.02")


def test_ota_net_yield_discounts_its_flows_back_to_the_price_paid() -> None:
    leg = price_investment(_item("1000000", "7.5", 1826, "10", "OTA"), VALUE_DATE)
    rate = 1 + leg.net_yield_pct / 100
    value = sum((f.amount / rate ** (Decimal(f.day) / 365) for f in leg.cash_flows), Decimal(0))
    assert len(leg.cash_flows) == 6
    assert abs(value) < Decimal("0.01")


def test_ota_first_incomplete_period_is_prorated() -> None:
    # Échéance dans 1 an et demi : premier coupon sur 180 j d'une période de 365 j.
    item = _item("365000000", "10", 546, kind="OTA")
    assert _flows(item)[1:] == [(180, "18000000.00"), (546, "401500000.00")]


def test_ota_maturing_on_february_29() -> None:
    flows = _flows(_item("1000", "10", 1096, kind="OTA"), date(2029, 2, 28))
    assert [day for day, _ in flows] == [0, 365, 730, 1096]


@pytest.mark.parametrize("kind", ["BTA", "OTA"])
def test_zero_rate_loses_exactly_the_fees(kind: str) -> None:
    leg = price_investment(_item("1000000", "0", 365, "25", kind), VALUE_DATE)
    assert leg.gross_interest == 0
    assert leg.net_interest == Decimal("-2500")
    assert _near(leg.gross_yield_pct, "0.0000")
    assert _near(leg.net_yield_pct, "-0.2494")  # 1 / 1,0025 - 1


def test_one_day_placement_can_cost_more_than_it_earns() -> None:
    # 1 Md x 5 % / 360 = 138 908,18 d'intérêts précomptés contre 500 000 de frais
    leg = price_investment(_item("1000000000", "5", 1, "5"), VALUE_DATE)
    assert leg.net_interest == Decimal("-361091.82")
    assert leg.net_yield_pct < 0


def test_bta_discount_cannot_exceed_the_nominal() -> None:
    with pytest.raises(ValueError, match="précomptés"):
        price_investment(_item("1000", "40", 900), VALUE_DATE)


def test_long_placement_is_supported() -> None:
    assert len(price_investment(_item("1000", "7", 3650, kind="OTA"), VALUE_DATE).cash_flows) > 10


def test_aggregation_is_weighted_by_amount() -> None:
    # OTA d'un an : rendement = taux. (9 Md x 4 % + 1 Md x 8 %) / 10 Md = 4,4 %, pas 6 %.
    metrics = aggregate_investments(
        [
            _item("9000000000", "4", 365, kind="OTA"),
            _item("1000000000", "8", 365, "10", "OTA"),
        ],
        VALUE_DATE,
        residual_liquidity_end_of_horizon=Decimal(0),
    )
    assert metrics.total_invested == Decimal("10000000000")
    assert metrics.weighted_gross_yield_pct == Decimal("4.4")
    assert metrics.weighted_net_yield_pct == Decimal("4.3892")  # 1,08/1,001 - 1 = 7,8921 %
    assert metrics.total_fees == Decimal("1000000")


def test_aggregated_fees_match_the_sum_of_displayed_fees() -> None:
    items = [_item("33333.33", "5", 91, "7")] * 3
    metrics = aggregate_investments(items, VALUE_DATE, residual_liquidity_end_of_horizon=Decimal(0))
    assert metrics.total_fees == sum(price_investment(i, VALUE_DATE).fee_amount for i in items)


def test_no_placement_gives_zero_metrics() -> None:
    metrics = aggregate_investments([], VALUE_DATE, residual_liquidity_end_of_horizon=Decimal("42"))
    assert metrics.total_invested == metrics.weighted_net_yield_pct == metrics.total_fees == 0
    assert metrics.residual_liquidity_end_of_horizon == Decimal("42")


def test_every_assumption_is_tagged() -> None:
    assert all(t.startswith(("HYPOTHESE_DEMO", "A_VALIDER_METIER")) for t in ASSUMPTIONS)
