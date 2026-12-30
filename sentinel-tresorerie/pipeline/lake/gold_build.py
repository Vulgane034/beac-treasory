"""Publication Gold : reconstruit `gold.*` depuis `silver.*` (ticket T1.3, ADR 0002).

La reconstruction est complète et tient dans une seule transaction : en cas
d'incohérence, la version précédente de gold reste intacte et l'échec est tracé.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import delete
from sqlalchemy.orm import Session

from pipeline.common.logging import get_logger
from pipeline.lake.gold_models import (
    CashFlowGold,
    CashPositionGold,
    CounterpartyGold,
    EntityGold,
    ExposureGold,
    InstrumentGold,
    MarketAuctionGold,
    MarketObservationGold,
    RegulatoryBalanceGold,
)
from pipeline.lake.models import Layer, LineageEvent, LineageOperation, LineageStatus
from pipeline.lake.silver_conform import SilverModel
from pipeline.lake.silver_models import (
    CashFlowSilver,
    CashPositionSilver,
    CounterpartySilver,
    EntitySilver,
    ExposureSilver,
    InstrumentSilver,
    MarketAuctionSilver,
    MarketObservationSilver,
    RegulatoryBalanceSilver,
)

logger = get_logger(__name__)

GoldModel = (
    type[CashFlowGold]
    | type[CashPositionGold]
    | type[CounterpartyGold]
    | type[EntityGold]
    | type[ExposureGold]
    | type[InstrumentGold]
    | type[MarketAuctionGold]
    | type[MarketObservationGold]
    | type[RegulatoryBalanceGold]
)

_GOLD_MODELS: dict[str, GoldModel] = {
    "treasury_entity": EntityGold,
    "treasury_cash_position": CashPositionGold,
    "treasury_cash_flow": CashFlowGold,
    "treasury_instrument_catalog": InstrumentGold,
    "treasury_counterparty": CounterpartyGold,
    "treasury_exposure": ExposureGold,
    "treasury_regulatory_balance": RegulatoryBalanceGold,
    "market_observation": MarketObservationGold,
    "market_auction": MarketAuctionGold,
}


class GoldConsistencyError(ValueError):
    """Silver n'est pas publiable : gold est laissé dans son état précédent."""


@dataclass
class GoldPublishResult:
    batch_id: str
    row_counts: dict[str, int] = field(default_factory=dict)
    status: LineageStatus = LineageStatus.success


def _find_inconsistencies(
    entities: list[EntitySilver],
    positions: list[CashPositionSilver],
    flows: list[CashFlowSilver],
    counterparties: list[CounterpartySilver],
    exposures: list[ExposureSilver],
    balances: list[RegulatoryBalanceSilver],
) -> list[str]:
    """Contrôles inter-entités, que silver ne peut pas voir ligne à ligne.

    `source_dataset` relie des flux à LEUR position : sans ce lien, deux arrêtés
    successifs aux horizons chevauchants seraient additionnés.
    """
    if not positions:
        return ["aucune position de trésorerie en silver"]

    problems: list[str] = []
    for label, values in (
        ("as_of_date et entity_id", [f"{p.as_of_date} {p.entity_id}" for p in positions]),
        ("source_dataset", [p.source_dataset for p in positions]),
    ):
        duplicates = sorted({value for value in values if values.count(value) > 1})
        if duplicates:
            problems.append(f"plusieurs positions pour {label} = {', '.join(duplicates)}")

    known = {entity.entity_id for entity in entities}
    unknown = sorted({p.entity_id for p in positions} - known)
    if unknown:
        problems.append(f"positions d'entités inconnues : {', '.join(unknown)}")

    as_of_by_source = {p.source_dataset: p.as_of_date for p in positions}
    orphans = [f.flow_id for f in flows if f.source_dataset not in as_of_by_source]
    if orphans:
        problems.append(f"{len(orphans)} flux sans position associée (ex. {orphans[0]})")
    early = [
        f.flow_id
        for f in flows
        if f.source_dataset in as_of_by_source and f.flow_date < as_of_by_source[f.source_dataset]
    ]
    if early:
        problems.append(f"{len(early)} flux antérieurs à l'arrêté (ex. {early[0]})")

    known_counterparties = {item.counterparty_id for item in counterparties}
    arrested = {(p.as_of_date, p.entity_id) for p in positions}
    for label, detached in (
        (
            "contrepartie connue",
            [e for e in exposures if e.counterparty_id not in known_counterparties],
        ),
        (
            "position au même arrêté",
            [e for e in exposures if (e.as_of_date, e.entity_id) not in arrested],
        ),
    ):
        if detached:
            problems.append(
                f"{len(detached)} engagements sans {label} (ex. {detached[0].exposure_id})"
            )

    keys = [(b.as_of_date, b.entity_id) for b in balances]
    if len(set(keys)) != len(keys):
        problems.append("plusieurs bilans réglementaires pour une banque et une date")
    if set(keys) - arrested:
        problems.append(f"{len(set(keys) - arrested)} bilans réglementaires sans position")
    # Sans fonds propres, la limite de 25 % ne peut pas être vérifiée : on refuse le silence.
    unlimited = {(e.as_of_date, e.entity_id) for e in exposures} - set(keys)
    if unlimited:
        problems.append(f"engagements sans fonds propres pour {len(unlimited)} banque(s)")
    return problems


def _to_gold(row: SilverModel, model: GoldModel, publish_batch_id: str) -> object:
    technical = {"silver_batch_id": row.batch_id, "publish_batch_id": publish_batch_id}
    business = {
        name: getattr(row, name) for name in model.__table__.columns.keys() if name not in technical
    }
    return model(**business, **technical)


def publish_gold(
    batch_id: str, *, session: Session, actor: str = "pipeline.lake.gold_build"
) -> GoldPublishResult:
    """Remplace tout le contenu de gold ; `batch_id` identifie cette publication.

    Commit la session en cas de succès comme d'échec (le lignage d'échec est conservé).
    """
    started_at = datetime.now(UTC)
    entities = session.query(EntitySilver).all()
    positions = session.query(CashPositionSilver).all()
    flows = session.query(CashFlowSilver).all()
    counterparties = session.query(CounterpartySilver).all()
    exposures = session.query(ExposureSilver).all()
    balances = session.query(RegulatoryBalanceSilver).all()
    rows_by_dataset: dict[str, list[SilverModel]] = {
        "treasury_entity": list(entities),
        "treasury_cash_position": list(positions),
        "treasury_cash_flow": list(flows),
        "treasury_instrument_catalog": list(session.query(InstrumentSilver).all()),
        "treasury_counterparty": list(counterparties),
        "treasury_exposure": list(exposures),
        "treasury_regulatory_balance": list(balances),
        "market_observation": list(session.query(MarketObservationSilver).all()),
        "market_auction": list(session.query(MarketAuctionSilver).all()),
    }

    problems = _find_inconsistencies(
        entities, positions, flows, counterparties, exposures, balances
    )
    status = LineageStatus.failed if problems else LineageStatus.success
    result = GoldPublishResult(batch_id=batch_id, status=status)

    for dataset, rows in rows_by_dataset.items():
        if not problems:
            model = _GOLD_MODELS[dataset]
            session.execute(delete(model))
            session.add_all([_to_gold(row, model, batch_id) for row in rows])
            result.row_counts[dataset] = len(rows)
        session.add(
            LineageEvent(
                event_id=str(uuid.uuid4()),
                batch_id=batch_id,
                dataset=dataset,
                layer=Layer.gold,
                operation=LineageOperation.publish,
                upstream_ref=f"silver:{dataset}",
                row_count=result.row_counts.get(dataset, 0),
                checksum=None,
                actor=actor,
                started_at=started_at,
                finished_at=datetime.now(UTC),
                status=status,
            )
        )
    session.commit()

    if problems:
        logger.error("gold_publish_rejected", batch_id=batch_id, problems=problems)
        raise GoldConsistencyError("Publication gold refusée : " + " ; ".join(problems))
    logger.info("gold_published", batch_id=batch_id, row_counts=result.row_counts)
    return result
