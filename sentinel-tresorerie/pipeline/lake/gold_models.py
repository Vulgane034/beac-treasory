"""Modèles ORM du schéma `gold` (ticket T1.3) : entités de docs/data-dictionary.md.

`silver_batch_id` permet de remonter au lot validé, puis au fichier bronze ;
`publish_batch_id` identifie la publication qui a écrit la ligne.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, Date, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from pipeline.lake.models import LakeBase


class EntityGold(LakeBase):
    """Banque ou filiale du groupe (ADR 0004)."""

    __tablename__ = "entity"
    __table_args__ = {"schema": "gold"}

    entity_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    entity_name: Mapped[str] = mapped_column(String(100), nullable=False)
    country: Mapped[str] = mapped_column(String(50), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    silver_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    publish_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)


class CashPositionGold(LakeBase):
    __tablename__ = "cash_position"
    __table_args__ = (
        UniqueConstraint("as_of_date", "entity_id", name="uq_gold_cash_position_date_entity"),
        {"schema": "gold"},
    )

    position_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    entity_id: Mapped[str] = mapped_column(String(50), nullable=False)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    available_liquidity: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    mobilizable_liquidity: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    source_dataset: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    silver_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    publish_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)


class CashFlowGold(LakeBase):
    __tablename__ = "cash_flow"
    __table_args__ = {"schema": "gold"}

    flow_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    flow_date: Mapped[date] = mapped_column(Date, nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    certainty: Mapped[str] = mapped_column(String(20), nullable=False)
    source_dataset: Mapped[str] = mapped_column(String(100), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    silver_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    publish_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)


class InstrumentGold(LakeBase):
    __tablename__ = "instrument"
    __table_args__ = {"schema": "gold"}

    instrument_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    instrument_type: Mapped[str] = mapped_column(String(10), nullable=False)
    issuer_country: Mapped[str] = mapped_column(String(50), nullable=False)
    nominal_unit: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    tenor_days: Mapped[int] = mapped_column(Integer, nullable=False)
    rate_pct: Mapped[Decimal] = mapped_column(Numeric(9, 4), nullable=False)
    price_pct: Mapped[Decimal | None] = mapped_column(Numeric(9, 4), nullable=True)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    maturity_date: Mapped[date] = mapped_column(Date, nullable=False)
    day_count_convention: Mapped[str] = mapped_column(String(20), nullable=False)
    fee_bps: Mapped[Decimal] = mapped_column(Numeric(9, 4), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    silver_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    publish_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)


class CounterpartyGold(LakeBase):
    """Contrepartie fictive et sa limite, suivie au niveau du groupe."""

    __tablename__ = "counterparty"
    __table_args__ = {"schema": "gold"}

    counterparty_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    counterparty_name: Mapped[str] = mapped_column(String(100), nullable=False)
    counterparty_type: Mapped[str] = mapped_column(String(20), nullable=False)
    country: Mapped[str] = mapped_column(String(50), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    silver_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    publish_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)


class ExposureGold(LakeBase):
    """Engagement fictif d'une banque sur une contrepartie."""

    __tablename__ = "exposure"
    __table_args__ = {"schema": "gold"}

    exposure_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    entity_id: Mapped[str] = mapped_column(String(50), nullable=False)
    counterparty_id: Mapped[str] = mapped_column(String(50), nullable=False)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)
    product: Mapped[str] = mapped_column(String(30), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    days_past_due: Mapped[int] = mapped_column(Integer, nullable=False)
    provision_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    guarantee: Mapped[str] = mapped_column(String(20), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    silver_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    publish_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)


class RegulatoryBalanceGold(LakeBase):
    """Postes de bilan fictifs servant aux normes COBAC et BEAC."""

    __tablename__ = "regulatory_balance"
    __table_args__ = (
        UniqueConstraint("entity_id", "as_of_date", name="uq_gold_regulatory_balance"),
        {"schema": "gold"},
    )

    balance_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    entity_id: Mapped[str] = mapped_column(String(50), nullable=False)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)
    net_own_funds: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    risk_weighted_assets: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    sight_deposits: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    savings_deposits: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    term_deposits: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    term_deposits_under_1m: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    central_bank_drawing_rights: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    customer_loans_due_under_1m: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    customer_debit_accounts: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    off_balance_commitments: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    long_term_resources: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    long_term_uses: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    reserve_average_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    silver_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    publish_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)


class MarketObservationGold(LakeBase):
    """Donnée publique réelle : taux, courbe, encours ou volume."""

    __tablename__ = "market_observation"
    __table_args__ = {"schema": "gold"}

    observation_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    series: Mapped[str] = mapped_column(String(30), nullable=False)
    country: Mapped[str] = mapped_column(String(50), nullable=False)
    item: Mapped[str] = mapped_column(String(50), nullable=False)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    tenor_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    unit: Mapped[str] = mapped_column(String(10), nullable=False)
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    retrieved_on: Mapped[date] = mapped_column(Date, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    silver_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    publish_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)


class MarketAuctionGold(LakeBase):
    """Résultat public réel d'une adjudication de BTA ou d'OTA."""

    __tablename__ = "market_auction"
    __table_args__ = {"schema": "gold"}

    auction_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    country: Mapped[str] = mapped_column(String(50), nullable=False)
    auction_date: Mapped[date] = mapped_column(Date, nullable=False)
    instrument_type: Mapped[str] = mapped_column(String(10), nullable=False)
    tenor_label: Mapped[str] = mapped_column(String(50), nullable=False)
    amount_sought: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    amount_bid: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    amount_awarded: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    avg_rate_pct: Mapped[Decimal | None] = mapped_column(Numeric(9, 4), nullable=True)
    avg_yield_pct: Mapped[Decimal | None] = mapped_column(Numeric(9, 4), nullable=True)
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    retrieved_on: Mapped[date] = mapped_column(Date, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    silver_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    publish_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
