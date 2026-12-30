"""Checks `pandera` partagés entre les schémas Silver (ticket T1.2).

Les montants/taux sont des `decimal.Decimal` exacts stockés en colonne pandas
`object` (jamais un float — cf. AGENTS.md §5). Ces fonctions valident à la fois
le TYPE (instance de `Decimal`) et la VALEUR (borne) en un seul check, pour que
l'échec de type et l'échec de valeur remontent sous la même règle lisible en
quarantaine.
"""

from __future__ import annotations

from decimal import Decimal

import pandas as pd


def is_non_negative_decimal(series: pd.Series) -> pd.Series:
    return series.map(lambda v: isinstance(v, Decimal) and v >= 0)


def is_positive_decimal(series: pd.Series) -> pd.Series:
    return series.map(lambda v: isinstance(v, Decimal) and v > 0)


def is_true(series: pd.Series) -> pd.Series:
    """Phase démo : seule une donnée explicitement synthétique est admise."""
    return series.map(lambda v: v is True)


def is_positive_int(series: pd.Series) -> pd.Series:
    return series.map(lambda v: isinstance(v, int) and not isinstance(v, bool) and v > 0)


def is_false(series: pd.Series) -> pd.Series:
    """Donnée publique réelle : elle ne doit jamais se présenter comme fictive."""
    return series.map(lambda v: v is False)


def is_non_negative_int(series: pd.Series) -> pd.Series:
    return series.map(lambda v: isinstance(v, int) and not isinstance(v, bool) and v >= 0)


def is_https_url(series: pd.Series) -> pd.Series:
    return series.map(lambda v: isinstance(v, str) and v.startswith("https://"))
