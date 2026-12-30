"""Conformité Silver : valide les fichiers Bronze d'un lot via le schéma
`pandera` du dataset, déduplique par identité (dernière version par horodatage
Bronze), écrit les lignes conformes dans `silver.*` et met en quarantaine les
rejets — jamais un filtrage silencieux (ticket T1.2, ADR 0002).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

import pandas as pd
import pandera.pandas as pa
from sqlalchemy.orm import Session

from pipeline.common.logging import get_logger
from pipeline.lake.catalog import require_known_dataset
from pipeline.lake.contracts.readers import SOURCE_FILE_COLUMN, read_dataset_dataframe
from pipeline.lake.contracts.registry import SilverContractEntry, require_silver_contract
from pipeline.lake.models import (
    BronzeRegistryEntry,
    Layer,
    LineageEvent,
    LineageOperation,
    LineageStatus,
)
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
    SilverQuarantineEntry,
)

logger = get_logger(__name__)

BRONZE_DEPOSITED_AT_COLUMN = "_bronze_deposited_at"

SilverModel = (
    CashFlowSilver
    | CashPositionSilver
    | CounterpartySilver
    | EntitySilver
    | ExposureSilver
    | InstrumentSilver
    | MarketAuctionSilver
    | MarketObservationSilver
    | RegulatoryBalanceSilver
)

_SILVER_MODEL_BY_TABLE: dict[str, type[SilverModel]] = {
    "cash_flow": CashFlowSilver,
    "cash_position": CashPositionSilver,
    "entity": EntitySilver,
    "instrument": InstrumentSilver,
    "counterparty": CounterpartySilver,
    "exposure": ExposureSilver,
    "regulatory_balance": RegulatoryBalanceSilver,
    "market_observation": MarketObservationSilver,
    "market_auction": MarketAuctionSilver,
}


@dataclass
class SilverConformResult:
    dataset: str
    batch_id: str
    valid_count: int = 0
    quarantined_count: int = 0
    status: LineageStatus = LineageStatus.failed


def _load_bronze_files(session: Session, dataset: str, batch_id: str) -> list[BronzeRegistryEntry]:
    rows = (
        session.query(BronzeRegistryEntry)
        .filter_by(dataset=dataset, batch_id=batch_id)
        .order_by(BronzeRegistryEntry.id)
        .all()
    )
    # Un fichier déjà connu n'est pas ré-enregistré : le registre garde son lot
    # d'origine. Le lignage d'ingestion de CE lot permet de le retrouver par checksum.
    registered = {row.checksum for row in rows}
    ingested = session.query(LineageEvent.checksum).filter_by(
        dataset=dataset,
        batch_id=batch_id,
        operation=LineageOperation.ingest,
        status=LineageStatus.success,
    )
    already_known = {checksum for (checksum,) in ingested if checksum} - registered
    if already_known:
        rows += (
            session.query(BronzeRegistryEntry)
            .filter(
                BronzeRegistryEntry.dataset == dataset,
                BronzeRegistryEntry.checksum.in_(already_known),
            )
            .order_by(BronzeRegistryEntry.id)
            .all()
        )
    if not rows:
        raise ValueError(
            f"Aucun fichier bronze pour dataset='{dataset}' batch_id='{batch_id}' — "
            "ingérer d'abord via pipeline.lake.bronze_ingest.ingest_batch."
        )
    return rows


def _deduplicate_by_latest_bronze_version(
    df: pd.DataFrame, identity_column: str
) -> tuple[pd.DataFrame, list[tuple[str, str, str]]]:
    """Au sein du lot, ne garde qu'une ligne par clé d'identité : celle du
    fichier bronze le plus récemment déposé. Les lignes sans identité
    exploitable sont conservées telles quelles — elles seront individuellement
    rejetées par le schéma (règle `nullable=False`), jamais silencieusement
    écartées ici.

    Cas d'égalité stricte d'horodatage bronze entre deux lignes de même
    identité (ambigu par construction — aucun moyen de départager laquelle est
    "la plus récente") : **jamais une disparition silencieuse** (revue T1.2,
    motif de rejet). Tie-break documenté : la dernière occurrence du lot
    (index le plus élevé) est conservée ; la ou les autres sont retournées en
    second élément pour être mises en quarantaine par l'appelant, avec une
    règle explicite `duplicate_identity_same_bronze_timestamp`.
    """
    df = df.reset_index(drop=True)
    identity_present = df[identity_column].notna() & (
        df[identity_column].astype(str).str.strip() != ""
    )
    with_identity = df[identity_present]
    without_identity = df[~identity_present]

    tie_candidates: list[tuple[str, str, str]] = []

    if not with_identity.empty:
        keep_indices: list[int] = []
        for identity_value, group in with_identity.groupby(identity_column):
            max_timestamp = group[BRONZE_DEPOSITED_AT_COLUMN].max()
            tied = group[group[BRONZE_DEPOSITED_AT_COLUMN] == max_timestamp]
            kept_index = int(tied.index.max())
            keep_indices.append(kept_index)

            if len(tied) > 1:
                for idx in tied.index:
                    if idx == kept_index:
                        continue
                    tie_candidates.append(
                        (
                            str(identity_value),
                            "duplicate_identity_same_bronze_timestamp",
                            (
                                f"Doublon d'identité '{identity_value}' partageant un "
                                f"horodatage bronze strictement identique à la ligne "
                                f"conservée (index {kept_index}) — ligne d'index {idx} "
                                "écartée (tie-break : dernière occurrence du lot), "
                                "jamais une disparition silencieuse "
                                "(docs/data-governance.md §2)."
                            ),
                        )
                    )
        with_identity = with_identity.loc[sorted(keep_indices)]

    result_df = pd.concat([with_identity, without_identity]).sort_index()
    return result_df, tie_candidates


def _extract_quarantine_candidates(
    df: pd.DataFrame, identity_column: str, failure_cases: pd.DataFrame
) -> list[tuple[str, str, str]]:
    """Retourne une liste (row_ref, rule_violated, message), dédupliquée par
    (index de ligne, règle) — une violation dataframe-wide ne produit qu'UNE
    entrée malgré le détail par colonne que pandera verse dans failure_cases."""
    candidates: list[tuple[str, str, str]] = []
    seen: set[tuple[object, str]] = set()

    for _, failure in failure_cases.iterrows():
        index = failure["index"]
        check = str(failure["check"])
        key = (index, check)
        if key in seen:
            continue
        seen.add(key)

        if index is None or (isinstance(index, float) and pd.isna(index)):
            candidates.append(
                ("batch", check, f"Échec de validation non rattachable à une ligne : {check}")
            )
            continue

        row_index = int(index)
        row_ref = f"row:{row_index}"
        if identity_column in df.columns:
            identity_value = df.loc[row_index, identity_column]
            if pd.notna(identity_value) and str(identity_value).strip():
                row_ref = str(identity_value)

        column = failure["column"]
        message = f"{column} : {check}" if column else check
        candidates.append((row_ref, check, message))

    return candidates


def _validate(
    df: pd.DataFrame, contract: SilverContractEntry
) -> tuple[pd.DataFrame, list[tuple[str, str, str]]]:
    """Retourne (lignes conformes, rejets motivés). Un échec non rattachable à une
    ligne rejette tout le lot : dans le doute, rien n'est publié en silver."""
    missing = [
        name
        for name, column in contract.schema.columns.items()
        if column.required and name not in df.columns
    ]
    if missing:
        message = f"Colonnes obligatoires absentes : {', '.join(missing)}"
        return df.iloc[0:0], [("batch", "missing_required_column", message)]
    if df.empty:
        return df, [("batch", "empty_batch", "Aucune ligne de données dans le lot")]

    df, rejects = _deduplicate_by_latest_bronze_version(df, contract.identity_column)
    try:
        contract.schema.validate(df, lazy=True)
    except pa.errors.SchemaErrors as exc:
        failure_cases = exc.failure_cases
        rejects += _extract_quarantine_candidates(df, contract.identity_column, failure_cases)
        if failure_cases["index"].isna().any():
            return df.iloc[0:0], rejects
        df = df.drop(index=sorted({int(value) for value in failure_cases["index"]}))
    return df, rejects


def conform_dataset(
    dataset: str,
    batch_id: str,
    *,
    session: Session,
    actor: str = "pipeline.lake.silver_conform",
) -> SilverConformResult:
    require_known_dataset(dataset)
    contract = require_silver_contract(dataset)

    started_at = datetime.now(UTC)
    bronze_rows = _load_bronze_files(session, dataset, batch_id)
    deposited_at_by_path = {row.file_path: row.deposited_at for row in bronze_rows}

    df = read_dataset_dataframe(dataset, [Path(row.file_path) for row in bronze_rows])
    df[BRONZE_DEPOSITED_AT_COLUMN] = df[SOURCE_FILE_COLUMN].map(deposited_at_by_path)

    valid_df, quarantine_candidates = _validate(df, contract)

    result = SilverConformResult(dataset=dataset, batch_id=batch_id)

    model = _SILVER_MODEL_BY_TABLE[contract.silver_table]
    for _, row in valid_df.iterrows():
        _upsert_silver_row(session, model, contract.identity_column, row, batch_id)
        result.valid_count += 1

    for row_ref, rule_violated, message in quarantine_candidates:
        # `quarantined_count` reflète le résultat de CETTE validation (stable
        # d'un rejouage à l'autre) ; l'écriture en base, elle, reste
        # déduplipliquée (jamais de ligne en double pour le même rejet connu).
        result.quarantined_count += 1
        if _quarantine_entry_exists(session, dataset, batch_id, row_ref, rule_violated):
            continue
        session.add(
            SilverQuarantineEntry(
                dataset=dataset,
                batch_id=batch_id,
                row_ref=row_ref,
                rule_violated=rule_violated,
                message=message,
            )
        )

    if result.quarantined_count and result.valid_count:
        result.status = LineageStatus.partial
    elif result.quarantined_count:
        result.status = LineageStatus.failed
    else:
        result.status = LineageStatus.success

    session.add(
        LineageEvent(
            event_id=str(uuid.uuid4()),
            batch_id=batch_id,
            dataset=dataset,
            layer=Layer.silver,
            operation=LineageOperation.validate,
            upstream_ref=f"bronze:{dataset}:{batch_id}",
            row_count=result.valid_count,
            checksum=None,
            actor=actor,
            started_at=started_at,
            finished_at=datetime.now(UTC),
            status=result.status,
        )
    )
    session.commit()

    logger.info(
        "silver_conform_completed",
        dataset=dataset,
        batch_id=batch_id,
        valid_count=result.valid_count,
        quarantined_count=result.quarantined_count,
        status=result.status,
    )

    return result


def _quarantine_entry_exists(
    session: Session, dataset: str, batch_id: str, row_ref: str, rule_violated: str
) -> bool:
    existing = (
        session.query(SilverQuarantineEntry)
        .filter_by(dataset=dataset, batch_id=batch_id, row_ref=row_ref, rule_violated=rule_violated)
        .first()
    )
    return existing is not None


def _coerce_for_db(value: object) -> object:
    if isinstance(value, pd.Timestamp):
        return value.date()
    return value


def _upsert_silver_row(
    session: Session,
    model: type[SilverModel],
    identity_column: str,
    row: pd.Series,
    batch_id: str,
) -> None:
    identity_value = row[identity_column]
    bronze_deposited_at = row[BRONZE_DEPOSITED_AT_COLUMN]

    existing = cast(
        "SilverModel | None",
        session.query(model).filter_by(**{identity_column: identity_value}).first(),
    )
    if existing is not None and existing.bronze_deposited_at >= bronze_deposited_at:
        return  # Une version égale ou plus récente est déjà en silver : idempotent.

    values = {
        column.name: _coerce_for_db(row[column.name])
        for column in model.__table__.columns
        if column.name in row.index and column.name not in {"id", "updated_at"}
    }
    values["batch_id"] = batch_id
    values["bronze_deposited_at"] = bronze_deposited_at

    if existing is not None:
        for key, value in values.items():
            setattr(existing, key, value)
    else:
        session.add(model(**values))
