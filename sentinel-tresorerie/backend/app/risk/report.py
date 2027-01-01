"""Risque de contrepartie et risque de créance (ADR 0005 et 0006).

Le rapport mesure, il ne note pas : aucune probabilité de défaut n'est estimée. Les limites,
les classes de créances et les provisions minimales viennent de `rules.py`.
"""

from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.app.data_hub import CashFlow, CashPosition
from backend.app.decision import ConstraintSet, OptionStatus, check_liquidity_floor
from backend.app.liquidity import project_liquidity
from backend.app.risk.norms import NormStatus, judge, percent_of
from backend.app.risk.repository import Counterparty, Exposure, RegulatoryBalance
from backend.app.risk.rules import DOUBTFUL_AFTER_DAYS, PROVISION_SCHEDULES, RULE_BY_CODE, Rule

LimitStatus = Literal["met", "near", "breach", "no_limit", "to_confirm"]
"""`no_limit` : clientèle diffuse. `to_confirm` : États, voir OPEN_POINTS."""
LoanClass = Literal["performing", "overdue", "doubtful"]

REPAYMENT_CATEGORY = "remboursement_credits"
_ZERO = Decimal(0)
_CLASSES: tuple[LoanClass, ...] = ("performing", "overdue", "doubtful")
_SEVERITY: tuple[NormStatus, ...] = ("met", "near", "breach")


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class BankExposure(_Frozen):
    entity_id: str
    amount: Decimal
    own_funds_pct: Decimal
    status: LimitStatus


class CounterpartyExposure(_Frozen):
    counterparty: Counterparty
    amount: Decimal
    """Total du groupe, pour information : la limite se juge banque par banque."""
    share_pct: Decimal
    status: LimitStatus
    """La pire situation parmi les banques."""
    worst_entity_id: str
    """Banque pour laquelle ce client pèse le plus dans les fonds propres."""
    worst_own_funds_pct: Decimal
    excess: Decimal
    """Somme des dépassements de la limite, sur toutes les banques."""
    by_entity: list[BankExposure]


class ClassTotal(_Frozen):
    loan_class: LoanClass
    amount: Decimal
    share_pct: Decimal


class LoanBook(_Frozen):
    entity_id: str | None
    """None : tout le groupe."""
    total: Decimal
    classes: list[ClassTotal]
    distressed_amount: Decimal
    """Créances en souffrance : impayées et douteuses."""
    distressed_pct: Decimal
    doubtful_pct: Decimal
    doubtful_provisions: Decimal
    required_provisions: Decimal
    provision_gap: Decimal
    """Ce qui manque, créance par créance : un excédent n'en compense pas une autre."""


class RepaymentRisk(_Frozen):
    """Ce que devient le point bas si aucun remboursement de crédit attendu n'arrive."""

    entity_id: str
    expected_repayments: Decimal
    lowest_liquidity: Decimal
    status: OptionStatus
    lowest_if_unpaid: Decimal
    lowest_if_unpaid_date: date
    status_if_unpaid: OptionStatus


class RiskView(_Frozen):
    as_of_date: date
    horizon_days: int
    single_exposure_rule: Rule
    single_exposure_limits: dict[str, Decimal]
    """Plafond par client de chaque banque, en FCFA."""
    total_exposure: Decimal
    counterparties: list[CounterpartyExposure]
    """Du plus gros engagement au plus petit."""
    group_loans: LoanBook
    entity_loans: list[LoanBook]
    repayment_risks: list[RepaymentRisk]


def _pct(part: Decimal, whole: Decimal) -> Decimal:
    return (part * 100 / whole).quantize(Decimal("0.1")) if whole else _ZERO


def _total(exposures: Sequence[Exposure]) -> Decimal:
    return sum((exposure.amount for exposure in exposures), _ZERO)


def _limit_status(
    counterparty: Counterparty, amount: Decimal, own_funds: Decimal
) -> tuple[LimitStatus, Decimal]:
    """Situation et dépassement éventuel."""
    if counterparty.counterparty_type == "retail":
        return "no_limit", _ZERO
    if counterparty.counterparty_type == "sovereign":
        return "to_confirm", _ZERO
    result = judge("SINGLE_EXPOSURE", amount, own_funds)
    return result.status, max(_ZERO, -result.margin)


def _measure(
    counterparty: Counterparty,
    exposures: Sequence[Exposure],
    group_total: Decimal,
    balances: Mapping[str, RegulatoryBalance],
) -> CounterpartyExposure:
    banks: list[BankExposure] = []
    excess = _ZERO
    for entity_id in sorted({exposure.entity_id for exposure in exposures}):
        amount = _total([e for e in exposures if e.entity_id == entity_id])
        own_funds = balances[entity_id].net_own_funds
        status, over = _limit_status(counterparty, amount, own_funds)
        excess += over
        banks.append(
            BankExposure(
                entity_id=entity_id,
                amount=amount,
                own_funds_pct=_pct(amount, own_funds),
                status=status,
            )
        )
    worst = max(banks, key=lambda bank: bank.own_funds_pct)
    statuses = {bank.status for bank in banks}
    return CounterpartyExposure(
        counterparty=counterparty,
        amount=_total(exposures),
        share_pct=_pct(_total(exposures), group_total),
        status=next((level for level in reversed(_SEVERITY) if level in statuses), worst.status),
        worst_entity_id=worst.entity_id,
        worst_own_funds_pct=worst.own_funds_pct,
        excess=excess,
        by_entity=banks,
    )


def _days_for_class(loan: Exposure, loans: Sequence[Exposure], pooled: set[str]) -> int:
    """Contagion (R-2018/01, art. 10) : un client douteux l'est pour tous ses crédits.

    Elle ne s'applique pas à une ligne qui regroupe beaucoup de clients différents.
    """
    if loan.counterparty_id in pooled:
        return loan.days_past_due
    worst = max(
        other.days_past_due
        for other in loans
        if (other.entity_id, other.counterparty_id) == (loan.entity_id, loan.counterparty_id)
    )
    return worst if worst > DOUBTFUL_AFTER_DAYS else loan.days_past_due


def _class_of(days_past_due: int) -> LoanClass:
    if days_past_due > DOUBTFUL_AFTER_DAYS:
        return "doubtful"
    return "overdue" if days_past_due > 0 else "performing"


def required_provision(loan: Exposure, days_past_due: int) -> Decimal:
    """Minimum exigé (R-2018/01, art. 18), qui monte à chaque clôture annuelle au 31 décembre.

    A_VALIDER_METIER : la première clôture après le déclassement compte pour la 1re année.
    """
    if days_past_due <= DOUBTFUL_AFTER_DAYS:
        return _ZERO
    downgraded_on = loan.as_of_date - timedelta(days=days_past_due - DOUBTFUL_AFTER_DAYS - 1)
    closings = loan.as_of_date.year - downgraded_on.year
    if (loan.as_of_date.month, loan.as_of_date.day) == (12, 31):
        closings += 1  # arrêté le jour même de la clôture
    if closings == 0:
        return _ZERO
    schedule = PROVISION_SCHEDULES[loan.guarantee]
    return percent_of(loan.amount, schedule[min(closings, len(schedule)) - 1])


def _loan_book(entity_id: str | None, loans: Sequence[Exposure], pooled: set[str]) -> LoanBook:
    total = _total(loans)
    days = {loan.exposure_id: _days_for_class(loan, loans, pooled) for loan in loans}
    by_class: dict[LoanClass, list[Exposure]] = {name: [] for name in _CLASSES}
    for loan in loans:
        by_class[_class_of(days[loan.exposure_id])].append(loan)
    doubtful = by_class["doubtful"]
    required = {
        loan.exposure_id: required_provision(loan, days[loan.exposure_id]) for loan in doubtful
    }
    distressed = total - _total(by_class["performing"])
    return LoanBook(
        entity_id=entity_id,
        total=total,
        classes=[
            ClassTotal(loan_class=name, amount=_total(items), share_pct=_pct(_total(items), total))
            for name, items in by_class.items()
        ],
        distressed_amount=distressed,
        distressed_pct=_pct(distressed, total),
        doubtful_pct=_pct(_total(doubtful), total),
        doubtful_provisions=sum((loan.provision_amount for loan in doubtful), _ZERO),
        required_provisions=sum(required.values(), _ZERO),
        provision_gap=sum(
            (max(_ZERO, required[loan.exposure_id] - loan.provision_amount) for loan in doubtful),
            _ZERO,
        ),
    )


def _repayment_risk(
    position: CashPosition,
    flows: Sequence[CashFlow],
    constraint_set: ConstraintSet,
    horizon_days: int,
) -> RepaymentRisk:
    kept = [flow for flow in flows if flow.category != REPAYMENT_CATEGORY]
    outcomes = []
    for scenario in (flows, kept):
        points = project_liquidity(position, scenario, [], horizon_days)
        breach = check_liquidity_floor(points, constraint_set)
        status: OptionStatus = "tenable"
        if breach is not None:
            status = "breach" if breach.severity == "breach" else "warning"
        outcomes.append((min(points, key=lambda p: p.post_investment_liquidity), status))
    (lowest, status), (unpaid, status_if_unpaid) = outcomes
    return RepaymentRisk(
        entity_id=position.entity_id,
        expected_repayments=sum(
            (f.amount for f in flows if f.category == REPAYMENT_CATEGORY), _ZERO
        ),
        lowest_liquidity=lowest.post_investment_liquidity,
        status=status,
        lowest_if_unpaid=unpaid.post_investment_liquidity,
        lowest_if_unpaid_date=unpaid.projected_date,
        status_if_unpaid=status_if_unpaid,
    )


def build_risk_view(
    counterparties: Sequence[Counterparty],
    exposures: Sequence[Exposure],
    positions: Sequence[CashPosition],
    balances: Mapping[str, RegulatoryBalance],
    flows_by_entity: Mapping[str, Sequence[CashFlow]],
    constraint_set: ConstraintSet,
    horizon_days: int,
) -> RiskView:
    """`exposures`, `positions` et `balances` : tous au même arrêté."""
    dates = {position.as_of_date for position in positions} | {e.as_of_date for e in exposures}
    if len(dates) != 1:
        raise ValueError("Engagements et positions doivent partager une seule date d'arrêté")
    total = _total(exposures)
    held = [
        (item, [e for e in exposures if e.counterparty_id == item.counterparty_id])
        for item in counterparties
    ]
    loans = [exposure for exposure in exposures if exposure.product == "customer_loan"]
    pooled = {c.counterparty_id for c in counterparties if c.counterparty_type == "retail"}
    rule = RULE_BY_CODE["SINGLE_EXPOSURE"]
    return RiskView(
        as_of_date=dates.pop(),
        horizon_days=horizon_days,
        single_exposure_rule=rule,
        single_exposure_limits={
            p.entity_id: percent_of(balances[p.entity_id].net_own_funds, rule.threshold_pct)
            for p in positions
        },
        total_exposure=total,
        counterparties=sorted(
            (_measure(item, lines, total, balances) for item, lines in held if lines),
            key=lambda item: item.amount,
            reverse=True,
        ),
        group_loans=_loan_book(None, loans, pooled),
        entity_loans=[
            _loan_book(
                p.entity_id, [loan for loan in loans if loan.entity_id == p.entity_id], pooled
            )
            for p in positions
        ],
        repayment_risks=[
            _repayment_risk(p, flows_by_entity[p.entity_id], constraint_set, horizon_days)
            for p in positions
        ],
    )
