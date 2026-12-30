"""Lecture des fichiers Bronze en DataFrame typé, avant validation Silver.

Convertit explicitement les colonnes monétaires en `decimal.Decimal` (jamais un
float, cf. AGENTS.md §5), les dates en `datetime64[ns]`, et les booléens à
partir de leur représentation texte CSV. Une valeur non convertible devient
`None`/`NaT` plutôt que de faire échouer toute la lecture — elle sera rejetée
par le schéma `pandera` correspondant (donc mise en quarantaine, jamais un
échec silencieux) plutôt que par cette fonction.
"""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd

SOURCE_FILE_COLUMN = "_bronze_file_path"

DATE_COLUMNS: dict[str, list[str]] = {
    "treasury_cash_flow": ["flow_date"],
    "treasury_cash_position": ["as_of_date"],
    "treasury_instrument_catalog": ["issue_date", "maturity_date"],
    "treasury_exposure": ["as_of_date"],
    "treasury_regulatory_balance": ["as_of_date"],
    "market_observation": ["period_end", "retrieved_on"],
    "market_auction": ["auction_date", "retrieved_on"],
}

DECIMAL_COLUMNS: dict[str, list[str]] = {
    "treasury_cash_flow": ["amount"],
    "treasury_cash_position": ["available_liquidity", "mobilizable_liquidity"],
    "treasury_instrument_catalog": ["nominal_unit", "rate_pct", "price_pct", "fee_bps"],
    "treasury_exposure": ["amount", "provision_amount"],
    "treasury_regulatory_balance": [
        "net_own_funds",
        "risk_weighted_assets",
        "sight_deposits",
        "savings_deposits",
        "term_deposits",
        "term_deposits_under_1m",
        "central_bank_drawing_rights",
        "customer_loans_due_under_1m",
        "customer_debit_accounts",
        "off_balance_commitments",
        "long_term_resources",
        "long_term_uses",
        "reserve_average_balance",
    ],
    "market_observation": ["value"],
    "market_auction": ["amount_sought"],
}

# Colonnes facultatives : vide = absent. Un texte illisible est gardé tel quel, pour être
# rejeté par le contrat au lieu de passer pour une valeur absente.
OPTIONAL_DECIMAL_COLUMNS: dict[str, list[str]] = {
    "market_auction": ["amount_bid", "amount_awarded", "avg_rate_pct", "avg_yield_pct"],
}
OPTIONAL_INT_COLUMNS: dict[str, list[str]] = {"market_observation": ["tenor_days"]}

INT_COLUMNS: dict[str, list[str]] = {
    "treasury_instrument_catalog": ["tenor_days"],
    "treasury_exposure": ["days_past_due"],
    "market_observation": ["rank"],
}

BOOL_COLUMNS: dict[str, list[str]] = {
    "treasury_counterparty": ["is_synthetic"],
    "treasury_exposure": ["is_synthetic"],
    "treasury_regulatory_balance": ["is_synthetic"],
    "market_observation": ["is_synthetic"],
    "market_auction": ["is_synthetic"],
    "treasury_entity": ["is_synthetic"],
    "treasury_cash_flow": ["is_synthetic"],
    "treasury_cash_position": ["is_synthetic"],
    "treasury_instrument_catalog": ["is_synthetic"],
}


def _to_decimal(value: object) -> Decimal | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if text == "" or text.lower() in {"nan", "none"}:
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def _to_int(value: object) -> int | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    try:
        return int(text)
    except ValueError:
        return None


def _is_blank(value: object) -> bool:
    return value is None or (isinstance(value, float) and pd.isna(value)) or not str(value).strip()


def _to_bool(value: object) -> bool | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip().lower()
    if text in {"true", "1", "yes"}:
        return True
    if text in {"false", "0", "no"}:
        return False
    return None


def _optional(series: pd.Series, convert: Callable[[object], object]) -> pd.Series:
    values = []
    for raw in series:
        converted = convert(raw)
        values.append(None if _is_blank(raw) else raw if converted is None else converted)
    return pd.Series(values, index=series.index, dtype=object)


def read_dataset_dataframe(dataset: str, file_paths: list[Path]) -> pd.DataFrame:
    """Lit un ou plusieurs fichiers bronze d'un même dataset en un seul DataFrame.

    Chaque ligne porte `_bronze_file_path` (chemin du fichier bronze d'origine),
    utilisé pour la déduplication par horodatage de dépôt (voir silver_conform.py).
    """
    frames = []
    for path in file_paths:
        frame = pd.read_csv(path, dtype=str)
        frame[SOURCE_FILE_COLUMN] = str(path)
        frames.append(frame)

    df = pd.concat(frames, ignore_index=True) if len(frames) > 1 else frames[0].copy()

    for column in DATE_COLUMNS.get(dataset, []):
        if column in df.columns:
            df[column] = pd.to_datetime(df[column], errors="coerce")

    for column in DECIMAL_COLUMNS.get(dataset, []):
        if column in df.columns:
            df[column] = df[column].map(_to_decimal)

    for column in INT_COLUMNS.get(dataset, []):
        if column in df.columns:
            df[column] = df[column].map(_to_int)

    for column in OPTIONAL_DECIMAL_COLUMNS.get(dataset, []):
        if column in df.columns:
            df[column] = _optional(df[column], _to_decimal)

    for column in OPTIONAL_INT_COLUMNS.get(dataset, []):
        if column in df.columns:
            df[column] = _optional(df[column], _to_int)

    for column in BOOL_COLUMNS.get(dataset, []):
        if column in df.columns:
            df[column] = df[column].map(_to_bool)

    return df
