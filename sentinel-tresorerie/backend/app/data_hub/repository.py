"""Lecture de la couche gold.

Les tables sont décrites ici sans importer `pipeline` : l'image API n'embarque ni ce
paquet ni pandas (ADR 0003). Un test vérifie que ces colonnes existent bien en gold.
"""

from collections.abc import Sequence
from datetime import date, timedelta

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    func,
    select,
)
from sqlalchemy.orm import Session

from backend.app.data_hub.entities import CashFlow, CashPosition, GroupEntity, Instrument

metadata = MetaData(schema="gold")

entity_table = Table(
    "entity",
    metadata,
    Column("entity_id", String, primary_key=True),
    Column("entity_name", String),
    Column("country", String),
    Column("is_synthetic", Boolean),
)
cash_position_table = Table(
    "cash_position",
    metadata,
    Column("position_id", String, primary_key=True),
    Column("entity_id", String),
    Column("as_of_date", Date),
    Column("currency", String),
    Column("available_liquidity", Numeric(18, 2)),
    Column("mobilizable_liquidity", Numeric(18, 2)),
    Column("source_dataset", String),
    Column("is_synthetic", Boolean),
)
cash_flow_table = Table(
    "cash_flow",
    metadata,
    Column("flow_id", String, primary_key=True),
    Column("flow_date", Date),
    Column("direction", String),
    Column("amount", Numeric(18, 2)),
    Column("currency", String),
    Column("category", String),
    Column("certainty", String),
    Column("source_dataset", String),
    Column("is_synthetic", Boolean),
)
instrument_table = Table(
    "instrument",
    metadata,
    Column("instrument_id", String, primary_key=True),
    Column("instrument_type", String),
    Column("issuer_country", String),
    Column("nominal_unit", Numeric(18, 2)),
    Column("tenor_days", Integer),
    Column("rate_pct", Numeric(9, 4)),
    Column("price_pct", Numeric(9, 4)),
    Column("issue_date", Date),
    Column("maturity_date", Date),
    Column("day_count_convention", String),
    Column("fee_bps", Numeric(9, 4)),
    Column("is_synthetic", Boolean),
)


class CashPositionNotFoundError(LookupError):
    """Aucune position publiée pour la date d'arrêté (et l'entité) demandée."""


class AmbiguousEntityError(ValueError):
    """Plusieurs entités ont une position : en choisir une au hasard serait trompeur."""


def load_latest_as_of_date(session: Session) -> date:
    latest = session.scalar(select(func.max(cash_position_table.c.as_of_date)))
    if latest is None:
        raise CashPositionNotFoundError("Aucune position de trésorerie publiée")
    return latest


def load_entities(session: Session) -> list[GroupEntity]:
    rows = session.execute(select(entity_table).order_by(entity_table.c.entity_id))
    return [GroupEntity.model_validate(row) for row in rows]


def load_group_positions(session: Session, as_of_date: date) -> list[CashPosition]:
    rows = session.execute(
        select(cash_position_table)
        .where(cash_position_table.c.as_of_date == as_of_date)
        .order_by(cash_position_table.c.entity_id)
    ).all()
    if not rows:
        raise CashPositionNotFoundError(f"Aucune position de trésorerie au {as_of_date}")
    return [CashPosition.model_validate(row) for row in rows]


def load_cash_position(
    session: Session, as_of_date: date, entity_id: str | None = None
) -> CashPosition:
    """`entity_id` n'est facultatif que si une seule entité a une position à cette date."""
    positions = load_group_positions(session, as_of_date)
    if entity_id is not None:
        positions = [position for position in positions if position.entity_id == entity_id]
        if not positions:
            raise CashPositionNotFoundError(
                f"Aucune position de trésorerie au {as_of_date} pour {entity_id}"
            )
    if len(positions) > 1:
        raise AmbiguousEntityError(
            "Préciser entity_id : " + ", ".join(position.entity_id for position in positions)
        )
    return positions[0]


def load_flows_of(
    session: Session, positions: Sequence[CashPosition], horizon_days: int
) -> dict[str, list[CashFlow]]:
    """Flux de chaque position, par `entity_id`, de J0 à J+horizon inclus, triés par date.

    `source_dataset` relie un flux à SA position : deux arrêtés ne sont jamais mélangés.
    """
    if horizon_days <= 0:
        raise ValueError("horizon_days doit être strictement positif")
    flows: dict[str, list[CashFlow]] = {}
    for position in positions:
        rows = session.execute(
            select(cash_flow_table)
            .where(
                cash_flow_table.c.source_dataset == position.source_dataset,
                cash_flow_table.c.flow_date >= position.as_of_date,
                cash_flow_table.c.flow_date <= position.as_of_date + timedelta(days=horizon_days),
            )
            .order_by(cash_flow_table.c.flow_date, cash_flow_table.c.flow_id)
        )
        flows[position.entity_id] = [CashFlow.model_validate(row) for row in rows]
    return flows


def load_cash_flows(
    session: Session, as_of_date: date, horizon_days: int, entity_id: str | None = None
) -> list[CashFlow]:
    position = load_cash_position(session, as_of_date, entity_id)
    return load_flows_of(session, [position], horizon_days)[position.entity_id]


def load_instrument_catalog(session: Session) -> list[Instrument]:
    rows = session.execute(select(instrument_table).order_by(instrument_table.c.instrument_id))
    return [Instrument.model_validate(row) for row in rows]
