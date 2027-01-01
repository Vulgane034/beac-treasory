"""Fiche de décision (F09) : entité DecisionBrief de docs/data-dictionary.md."""

from collections import OrderedDict
from datetime import date, datetime
from decimal import Decimal
from threading import Lock
from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.app.api.schemas import ConstraintBreach
from backend.app.liquidity import StressReport

OptionStatus = Literal["tenable", "warning", "breach"]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class OpeningSituation(_Frozen):
    """Situation avant placement."""

    available_liquidity: Decimal
    mobilizable_liquidity: Decimal
    horizon_days: int
    total_inflows: Decimal
    total_outflows: Decimal


class ComparedOption(_Frozen):
    label: str
    total_invested: Decimal
    net_interest: Decimal
    net_yield_pct: Decimal
    lowest_liquidity: Decimal
    lowest_date: date
    residual_liquidity_end_of_horizon: Decimal
    status: OptionStatus


class DecisionImpacts(_Frozen):
    """Écart entre l'option proposée et « Sans placement »."""

    net_interest: Decimal
    lowest_liquidity_delta: Decimal
    residual_liquidity_delta: Decimal


class DecisionBrief(_Frozen):
    brief_id: str
    scenario_id: str
    entity_id: str
    as_of_date: date
    generated_at: datetime
    calculation_version: str
    constraints_version: str
    opening_situation: OpeningSituation
    data_sources: list[str]
    assumptions: list[str]
    compared_options: list[ComparedOption]
    impacts: DecisionImpacts
    stress_test: StressReport
    constraint_breaches: list[ConstraintBreach]
    limits: list[str]
    status: Literal["draft", "submitted", "approved", "rejected"] = "draft"
    validator_id: str | None = None
    validated_at: datetime | None = None
    validator_comment: str | None = None


class BriefStore:
    """Dernières fiches calculées, en mémoire : perdues à l'arrêt du serveur.

    `None` garde la trace d'un scénario bloqué, donc sans fiche. Une nouvelle simulation
    remplace la précédente de même `scenario_id`. Persistance et historique : lot J33-J38.
    """

    def __init__(self, max_size: int = 200) -> None:
        self._briefs: OrderedDict[str, DecisionBrief | None] = OrderedDict()
        self._max_size = max_size
        self._lock = Lock()

    def save(self, scenario_id: str, brief: DecisionBrief | None) -> None:
        with self._lock:
            self._briefs[scenario_id] = brief
            self._briefs.move_to_end(scenario_id)
            if len(self._briefs) > self._max_size:
                self._briefs.popitem(last=False)

    def get(self, scenario_id: str) -> DecisionBrief | None:
        """Lève KeyError si le scénario n'a pas été simulé."""
        with self._lock:
            return self._briefs[scenario_id]
