"""Modèles ORM du schéma `silver` (ticket T1.2) — mêmes entités que
docs/data-dictionary.md, après validation `pandera` et déduplication.

Partage `LakeBase` (pipeline.lake.models) : un seul schéma PostgreSQL logique
`lake`/`silver`/`gold` dans la même base physique, des `Base` SQLAlchemy
distinctes par couche pour garder les migrations et les modèles lisibles
indépendamment.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from pipeline.lake.models import LakeBase


class CashFlowSilver(LakeBase):
    __tablename__ = "cash_flow"
    __table_args__ = {"schema": "silver"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    flow_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    flow_date: Mapped[date] = mapped_column(Date, nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    certainty: Mapped[str] = mapped_column(String(20), nullable=False)
    source_dataset: Mapped[str] = mapped_column(String(100), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    bronze_deposited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class EntitySilver(LakeBase):
    """Banque ou filiale du groupe."""

    __tablename__ = "entity"
    __table_args__ = {"schema": "silver"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entity_id: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    entity_name: Mapped[str] = mapped_column(String(100), nullable=False)
    country: Mapped[str] = mapped_column(String(50), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    bronze_deposited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CashPositionSilver(LakeBase):
    __tablename__ = "cash_position"
    __table_args__ = {"schema": "silver"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    position_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    entity_id: Mapped[str] = mapped_column(String(50), nullable=False)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    available_liquidity: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    mobilizable_liquidity: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    source_dataset: Mapped[str] = mapped_column(String(100), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    bronze_deposited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class InstrumentSilver(LakeBase):
    __tablename__ = "instrument"
    __table_args__ = {"schema": "silver"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    instrument_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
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
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    bronze_deposited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CounterpartySilver(LakeBase):
    """Contrepartie fictive et sa limite, suivie au niveau du groupe."""

    __tablename__ = "counterparty"
    __table_args__ = {"schema": "silver"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    counterparty_id: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    counterparty_name: Mapped[str] = mapped_column(String(100), nullable=False)
    counterparty_type: Mapped[str] = mapped_column(String(20), nullable=False)
    country: Mapped[str] = mapped_column(String(50), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    bronze_deposited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ExposureSilver(LakeBase):
    """Engagement fictif d'une banque sur une contrepartie."""

    __tablename__ = "exposure"
    __table_args__ = {"schema": "silver"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exposure_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    entity_id: Mapped[str] = mapped_column(String(50), nullable=False)
    counterparty_id: Mapped[str] = mapped_column(String(50), nullable=False)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)
    product: Mapped[str] = mapped_column(String(30), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    days_past_due: Mapped[int] = mapped_column(Integer, nullable=False)
    provision_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    guarantee: Mapped[str] = mapped_column(String(20), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    bronze_deposited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class RegulatoryBalanceSilver(LakeBase):
    """Postes de bilan fictifs servant aux normes COBAC et BEAC."""

    __tablename__ = "regulatory_balance"
    __table_args__ = {"schema": "silver"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    balance_id: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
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
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    bronze_deposited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class MarketObservationSilver(LakeBase):
    """Donnée publique réelle : taux, courbe, encours ou volume."""

    __tablename__ = "market_observation"
    __table_args__ = {"schema": "silver"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    observation_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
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
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    bronze_deposited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class MarketAuctionSilver(LakeBase):
    """Résultat public réel d'une adjudication de BTA ou d'OTA."""

    __tablename__ = "market_auction"
    __table_args__ = {"schema": "silver"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    auction_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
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
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    bronze_deposited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SilverQuarantineEntry(LakeBase):
    """Une ligne par (ligne source, règle violée) — jamais un rejet silencieux."""

    __tablename__ = "quarantine"
    __table_args__ = {"schema": "silver"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset: Mapped[str] = mapped_column(String(100), nullable=False)
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    row_ref: Mapped[str] = mapped_column(String(200), nullable=False)
    rule_violated: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    quarantined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
