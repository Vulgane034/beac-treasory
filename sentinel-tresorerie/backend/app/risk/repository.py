"""Lecture des engagements en gold. Mêmes règles que `data_hub.repository` (ADR 0003)."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy import Boolean, Column, Date, Integer, Numeric, String, Table, select
from sqlalchemy.orm import Session

from backend.app.data_hub.repository import CashPositionNotFoundError, metadata

counterparty_table = Table(
    "counterparty",
    metadata,
    Column("counterparty_id", String, primary_key=True),
    Column("counterparty_name", String),
    Column("counterparty_type", String),
    Column("country", String),
    Column("is_synthetic", Boolean),
)
exposure_table = Table(
    "exposure",
    metadata,
    Column("exposure_id", String, primary_key=True),
    Column("entity_id", String),
    Column("counterparty_id", String),
    Column("as_of_date", Date),
    Column("product", String),
    Column("amount", Numeric(18, 2)),
    Column("days_past_due", Integer),
    Column("provision_amount", Numeric(18, 2)),
    Column("guarantee", String),
    Column("is_synthetic", Boolean),
)

regulatory_balance_table = Table(
    "regulatory_balance",
    metadata,
    Column("balance_id", String, primary_key=True),
    Column("entity_id", String),
    Column("as_of_date", Date),
    Column("net_own_funds", Numeric(18, 2)),
    Column("risk_weighted_assets", Numeric(18, 2)),
    Column("sight_deposits", Numeric(18, 2)),
    Column("savings_deposits", Numeric(18, 2)),
    Column("term_deposits", Numeric(18, 2)),
    Column("term_deposits_under_1m", Numeric(18, 2)),
    Column("central_bank_drawing_rights", Numeric(18, 2)),
    Column("customer_loans_due_under_1m", Numeric(18, 2)),
    Column("customer_debit_accounts", Numeric(18, 2)),
    Column("off_balance_commitments", Numeric(18, 2)),
    Column("long_term_resources", Numeric(18, 2)),
    Column("long_term_uses", Numeric(18, 2)),
    Column("reserve_average_balance", Numeric(18, 2)),
    Column("is_synthetic", Boolean),
)


class _Row(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    is_synthetic: bool


class Counterparty(_Row):
    counterparty_id: str
    counterparty_name: str
    counterparty_type: Literal["sovereign", "bank", "corporate", "retail"]
    country: str


class Exposure(_Row):
    exposure_id: str
    entity_id: str
    counterparty_id: str
    as_of_date: date
    product: Literal["government_security", "interbank_loan", "customer_loan"]
    amount: Decimal
    days_past_due: int
    provision_amount: Decimal
    guarantee: Literal["none", "types_1_2", "types_3_5"]
    """Garanties numérotées comme à l'article 19 du règlement COBAC R-2018/01."""


class RegulatoryBalance(_Row):
    """Postes de bilan d'une banque, au même arrêté que sa position."""

    balance_id: str
    entity_id: str
    as_of_date: date
    net_own_funds: Decimal
    risk_weighted_assets: Decimal
    sight_deposits: Decimal
    savings_deposits: Decimal
    term_deposits: Decimal
    term_deposits_under_1m: Decimal
    central_bank_drawing_rights: Decimal
    customer_loans_due_under_1m: Decimal
    customer_debit_accounts: Decimal
    off_balance_commitments: Decimal
    long_term_resources: Decimal
    long_term_uses: Decimal
    reserve_average_balance: Decimal


class MissingBalanceError(CashPositionNotFoundError):
    """Une banque a une position mais pas de bilan : ses normes ne sont pas calculables."""


def load_counterparties(session: Session) -> list[Counterparty]:
    rows = session.execute(
        select(counterparty_table).order_by(counterparty_table.c.counterparty_id)
    )
    return [Counterparty.model_validate(row) for row in rows]


def load_exposures(session: Session, as_of_date: date) -> list[Exposure]:
    rows = session.execute(
        select(exposure_table)
        .where(exposure_table.c.as_of_date == as_of_date)
        .order_by(exposure_table.c.exposure_id)
    )
    return [Exposure.model_validate(row) for row in rows]


def load_regulatory_balances(
    session: Session, as_of_date: date, entity_ids: Sequence[str]
) -> dict[str, RegulatoryBalance]:
    """Un bilan par banque demandée ; il en manque un, on le dit au lieu de l'ignorer."""
    rows = session.execute(
        select(regulatory_balance_table).where(regulatory_balance_table.c.as_of_date == as_of_date)
    )
    balances = {row.entity_id: RegulatoryBalance.model_validate(row) for row in rows}
    missing = [entity_id for entity_id in entity_ids if entity_id not in balances]
    if missing:
        raise MissingBalanceError(
            f"Aucun bilan réglementaire au {as_of_date} pour {', '.join(missing)}"
        )
    return balances
