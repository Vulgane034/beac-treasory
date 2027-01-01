"""Calcul déterministe d'un placement BTA/OTA simulé (F06, tickets T2 et T2b).

Conventions relevées dans des documents publiés par la BEAC pour le Cameroun en 2020
(annonces d'émission de BTA, note d'information OTA). A_VALIDER_METIER : à confirmer
pour aujourd'hui et pour les autres émetteurs avant tout usage réel.

- BTA : intérêts précomptés sur la valeur nominale, base ACT/360. L'investisseur verse
  VN x (1 - i x n/360) et reçoit VN à l'échéance.
- OTA : coupon annuel, année civile de 365 ou 366 jours, remboursement in fine.

`amount` est le montant décaissé hors frais, comme dans le contrat ProposedInvestmentItem.
"""

from collections.abc import Callable, Sequence
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel, ConfigDict

from backend.app.api.schemas import InvestmentMetrics, ProposedInvestmentItem

_CENT = Decimal("0.01")
_YIELD_STEP = Decimal("0.0001")

ASSUMPTIONS: tuple[str, ...] = (
    "A_VALIDER_METIER : BTA à intérêts précomptés sur le nominal, base ACT/360",
    "A_VALIDER_METIER : OTA à coupon annuel (année de 365 ou 366 jours), remboursé in fine",
    "HYPOTHESE_DEMO : OTA acheté au pair, sans coupon couru",
    "HYPOTHESE_DEMO : frais proportionnels au montant investi, payés à J0",
    "HYPOTHESE_DEMO : rendements actuariels base 365, pour comparer BTA et OTA",
    "HYPOTHESE_DEMO : fiscalité, coût de financement et arrondi au titre entier ignorés",
)


class InvestmentCashFlow(BaseModel):
    """Flux daté en jours depuis J0 ; négatif quand la banque décaisse."""

    model_config = ConfigDict(frozen=True)

    day: int
    amount: Decimal


class InvestmentLegResult(BaseModel):
    """Résultat d'un placement. Montants en FCFA au centime, taux actuariels en %."""

    model_config = ConfigDict(frozen=True)

    instrument_id: str
    amount: Decimal
    gross_interest: Decimal
    fee_amount: Decimal
    net_interest: Decimal
    gross_yield_pct: Decimal
    net_yield_pct: Decimal
    cash_flows: tuple[InvestmentCashFlow, ...]


def _round(value: Decimal) -> Decimal:
    return value.quantize(_CENT, ROUND_HALF_UP)


def _bta_receipts(item: ProposedInvestmentItem) -> list[tuple[int, Decimal]]:
    discount = item.rate_pct * item.tenor_days / 36_000
    if discount >= 1:
        raise ValueError("Taux et durée incompatibles avec des intérêts précomptés")
    return [(item.tenor_days, item.amount / (1 - discount))]


def _years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 février
        return day.replace(year=day.year - years, day=28)


def _ota_receipts(item: ProposedInvestmentItem, value_date: date) -> list[tuple[int, Decimal]]:
    """Coupons aux anniversaires de l'échéance ; première période incomplète au prorata."""
    maturity = value_date + timedelta(days=item.tenor_days)
    receipts: list[tuple[int, Decimal]] = []
    years = 0
    while (coupon_date := _years_before(maturity, years)) > value_date:
        previous = _years_before(maturity, years + 1)
        held_days = (coupon_date - max(previous, value_date)).days
        coupon = item.amount * item.rate_pct / 100 * held_days / (coupon_date - previous).days
        principal = item.amount if years == 0 else Decimal(0)
        receipts.append(((coupon_date - value_date).days, coupon + principal))
        years += 1
    return receipts[::-1]


def _actuarial_yield_pct(paid: Decimal, receipts: Sequence[tuple[int, Decimal]]) -> Decimal:
    """Taux annuel (base 365) qui égalise le montant payé et la valeur des recettes."""
    if len(receipts) == 1:
        day, received = receipts[0]
        return ((received / paid) ** (Decimal(365) / day) - 1) * 100

    def present_value(rate: Decimal) -> Decimal:
        return sum(
            (amount / (1 + rate) ** (Decimal(day) / 365) for day, amount in receipts), Decimal(0)
        )

    low, high = Decimal("-0.99"), Decimal(10)
    for _ in range(60):  # la valeur actuelle décroît avec le taux : dichotomie
        middle = (low + high) / 2
        low, high = (middle, high) if present_value(middle) > paid else (low, middle)
    return (low + high) / 2 * 100


def price_investment(item: ProposedInvestmentItem, value_date: date) -> InvestmentLegResult:
    exact = (
        _bta_receipts(item) if item.instrument_type == "BTA" else _ota_receipts(item, value_date)
    )
    receipts = [(day, _round(amount)) for day, amount in exact]
    fee_amount = _round(item.amount * item.fee_bps / 10_000)
    gross_interest = sum((amount for _, amount in receipts), Decimal(0)) - item.amount
    return InvestmentLegResult(
        instrument_id=item.instrument_id,
        amount=item.amount,
        gross_interest=gross_interest,
        fee_amount=fee_amount,
        net_interest=gross_interest - fee_amount,
        # Montants non arrondis : l'arrondi au centime fausserait le taux des petits placements.
        gross_yield_pct=_actuarial_yield_pct(item.amount, exact),
        net_yield_pct=_actuarial_yield_pct(item.amount * (1 + item.fee_bps / 10_000), exact),
        cash_flows=(
            InvestmentCashFlow(day=0, amount=-item.amount - fee_amount),
            *(InvestmentCashFlow(day=day, amount=amount) for day, amount in receipts),
        ),
    )


def aggregate_investments(
    items: Sequence[ProposedInvestmentItem],
    value_date: date,
    *,
    residual_liquidity_end_of_horizon: Decimal,
) -> InvestmentMetrics:
    """Indicateurs du scénario, taux pondérés par les montants (0 sans placement).

    La liquidité résiduelle vient du moteur de liquidité : le contrat InvestmentMetrics
    l'exige, mais ce module ne la calcule pas.
    """
    legs = [price_investment(item, value_date) for item in items]
    total = sum((leg.amount for leg in legs), Decimal(0))

    def weighted(rate_of: Callable[[InvestmentLegResult], Decimal]) -> Decimal:
        if not total:
            return Decimal(0)
        mean = sum((leg.amount * rate_of(leg) for leg in legs), Decimal(0)) / total
        return mean.quantize(_YIELD_STEP, ROUND_HALF_UP) + 0  # « + 0 » efface un éventuel -0

    return InvestmentMetrics(
        total_invested=total,
        weighted_gross_yield_pct=weighted(lambda leg: leg.gross_yield_pct),
        weighted_net_yield_pct=weighted(lambda leg: leg.net_yield_pct),
        total_fees=sum((leg.fee_amount for leg in legs), Decimal(0)),
        residual_liquidity_end_of_horizon=residual_liquidity_end_of_horizon,
    )
