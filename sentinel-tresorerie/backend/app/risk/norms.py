"""Calcul des normes COBAC et BEAC, banque par banque (ADR 0006).

Chaque norme est jugée sur les montants, jamais sur le ratio arrondi affiché.
"""

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.app.data_hub import CashPosition
from backend.app.risk.repository import Counterparty, Exposure, RegulatoryBalance
from backend.app.risk.rules import (
    LARGE_EXPOSURE_PCT,
    OPEN_POINTS,
    REGULATION_VERSION,
    RESERVE_SIGHT_PCT,
    RESERVE_TERM_PCT,
    RULE_BY_CODE,
    RULES,
    OpenPoint,
    Rule,
    RuleCode,
)

NormStatus = Literal["met", "near", "breach"]

_ZERO = Decimal(0)
# HYPOTHESE_DEMO, A_VALIDER_METIER : alertes internes, avant la limite réglementaire.
MIN_ALERT_RATIO = Decimal("1.2")
MAX_ALERT_RATIO = Decimal("0.8")


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class NormResult(_Frozen):
    code: RuleCode
    value_pct: Decimal
    status: NormStatus
    margin: Decimal
    """Montant disponible avant la limite ; négatif, c'est ce qui manque ou dépasse."""


class LiquidityLine(_Frozen):
    side: Literal["resource", "need"]
    label: str
    amount: Decimal
    weight_pct: Decimal
    weighted: Decimal


class BankNorms(_Frozen):
    entity_id: str
    net_own_funds: Decimal
    results: list[NormResult]
    liquidity_lines: list[LiquidityLine]
    liquidity_resources: Decimal
    liquidity_needs: Decimal
    required_reserves: Decimal
    held_reserves: Decimal
    sovereign_pct: Decimal
    """Prêts aux États en % des fonds propres : information, sans verdict."""


class NormsView(_Frozen):
    as_of_date: date
    regulation_version: str
    rules: list[Rule]
    banks: list[BankNorms]
    open_points: list[OpenPoint]


def percent_of(amount: Decimal, pct: Decimal) -> Decimal:
    return amount * pct / 100


def judge(code: RuleCode, value: Decimal, base: Decimal, *, alert: bool = True) -> NormResult:
    """`value` rapportée à `base`, comparée au seuil de la norme."""
    if base <= 0:
        raise ValueError(f"Base nulle ou négative pour {code}")
    rule = RULE_BY_CODE[code]
    bound = percent_of(base, rule.threshold_pct)
    margin = value - bound if rule.bound == "min" else bound - value
    status: NormStatus = "met"
    if margin < 0:
        status = "breach"
    elif alert and (
        value < bound * MIN_ALERT_RATIO if rule.bound == "min" else value >= bound * MAX_ALERT_RATIO
    ):
        status = "near"
    return NormResult(
        code=code,
        value_pct=(value * 100 / base).quantize(Decimal("0.1")),
        status=status,
        margin=margin,
    )


def _liquidity_lines(position: CashPosition, balance: RegulatoryBalance) -> list[LiquidityLine]:
    """Postes du règlement R-93/06 présents dans le jeu ; les autres valent zéro ici."""
    items: tuple[tuple[Literal["resource", "need"], str, Decimal, int], ...] = (
        ("resource", "Trésorerie disponible", position.available_liquidity, 100),
        ("resource", "Tirages BEAC possibles", balance.central_bank_drawing_rights, 100),
        ("resource", "Crédits dus sous un mois", balance.customer_loans_due_under_1m, 75),
        ("resource", "Comptes clients débiteurs", balance.customer_debit_accounts, 10),
        ("need", "Dépôts à vue", balance.sight_deposits, 25),
        ("need", "Dépôts à terme, un mois", balance.term_deposits_under_1m, 50),
        ("need", "Épargne", balance.savings_deposits, 10),
        ("need", "Engagements hors bilan", balance.off_balance_commitments, 2),
    )
    return [
        LiquidityLine(
            side=side,
            label=label,
            amount=amount,
            weight_pct=Decimal(weight),
            weighted=percent_of(amount, Decimal(weight)),
        )
        for side, label, amount, weight in items
    ]


def named_exposures(
    entity_id: str, exposures: Sequence[Exposure], counterparties: Mapping[str, Counterparty]
) -> dict[str, Decimal]:
    """Engagements d'une banque par client nommé, hors États et hors clientèle diffuse."""
    totals: dict[str, Decimal] = {}
    for exposure in exposures:
        kind = counterparties[exposure.counterparty_id].counterparty_type
        if exposure.entity_id == entity_id and kind in ("bank", "corporate"):
            key = exposure.counterparty_id
            totals[key] = totals.get(key, _ZERO) + exposure.amount
    return totals


def _bank_norms(
    position: CashPosition,
    balance: RegulatoryBalance,
    exposures: Sequence[Exposure],
    counterparties: Mapping[str, Counterparty],
) -> BankNorms:
    lines = _liquidity_lines(position, balance)
    resources = sum((line.weighted for line in lines if line.side == "resource"), _ZERO)
    needs = sum((line.weighted for line in lines if line.side == "need"), _ZERO)
    required = percent_of(
        balance.sight_deposits + balance.savings_deposits, RESERVE_SIGHT_PCT
    ) + percent_of(balance.term_deposits, RESERVE_TERM_PCT)
    own_funds = balance.net_own_funds
    named = named_exposures(position.entity_id, exposures, counterparties)
    large = percent_of(own_funds, LARGE_EXPOSURE_PCT)
    sovereign = sum(
        (
            exposure.amount
            for exposure in exposures
            if exposure.entity_id == position.entity_id
            and counterparties[exposure.counterparty_id].counterparty_type == "sovereign"
        ),
        _ZERO,
    )
    return BankNorms(
        entity_id=position.entity_id,
        net_own_funds=own_funds,
        results=[
            judge("LIQUIDITY_RATIO", resources, needs),
            # Une banque constitue ses réserves au plus juste : pas d'alerte avant le minimum.
            judge("RESERVE_REQUIREMENT", balance.reserve_average_balance, required, alert=False),
            judge("SINGLE_EXPOSURE", max(named.values(), default=_ZERO), own_funds),
            judge(
                "LARGE_EXPOSURES", sum((a for a in named.values() if a > large), _ZERO), own_funds
            ),
            judge("TRANSFORMATION", balance.long_term_resources, balance.long_term_uses),
            judge("RISK_COVERAGE", own_funds, balance.risk_weighted_assets),
        ],
        liquidity_lines=lines,
        liquidity_resources=resources,
        liquidity_needs=needs,
        required_reserves=required,
        held_reserves=balance.reserve_average_balance,
        sovereign_pct=(sovereign * 100 / own_funds).quantize(Decimal("0.1")),
    )


def build_norms_view(
    positions: Sequence[CashPosition],
    balances: Mapping[str, RegulatoryBalance],
    exposures: Sequence[Exposure],
    counterparties: Sequence[Counterparty],
) -> NormsView:
    """`positions`, bilans et engagements : tous au même arrêté."""
    dates = {p.as_of_date for p in positions} | {
        balances[p.entity_id].as_of_date for p in positions
    }
    dates |= {exposure.as_of_date for exposure in exposures}
    if len(dates) != 1:
        raise ValueError("Positions, bilans et engagements doivent partager une date d'arrêté")
    by_id = {item.counterparty_id: item for item in counterparties}
    return NormsView(
        as_of_date=dates.pop(),
        regulation_version=REGULATION_VERSION,
        rules=list(RULES),
        banks=[_bank_norms(p, balances[p.entity_id], exposures, by_id) for p in positions],
        open_points=list(OPEN_POINTS),
    )
