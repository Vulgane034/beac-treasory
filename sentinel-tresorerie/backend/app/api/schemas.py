"""Contrats inter-agents et schémas API de référence (§9.1 du cadrage)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ExpectedFlowItem(BaseModel):
    """Flux net ou unitaire attendu sur l'horizon de prévision."""

    model_config = ConfigDict(extra="forbid")

    flow_date: date
    direction: Literal["inflow", "outflow"]
    amount: Decimal = Field(ge=0, description="Montant en FCFA")
    category: str = Field(min_length=1, max_length=64)
    certainty: Literal["contractual", "behavioral"] = "behavioral"


class ProposedInvestmentItem(BaseModel):
    """Option de placement BTA/OTA soumise à simulation."""

    model_config = ConfigDict(extra="forbid")

    instrument_id: str = Field(min_length=1, max_length=64)
    instrument_type: Literal["BTA", "OTA"]
    amount: Decimal = Field(gt=0, description="Montant investi en FCFA")
    rate_pct: Decimal = Field(ge=0, description="Taux annuel en pourcentage (ex. 4.8)")
    tenor_days: int = Field(gt=0, description="Durée en jours")
    fee_bps: Decimal = Field(default=Decimal("0"), ge=0)


class ScenarioInput(BaseModel):
    """Contrat d'entrée standard pour une simulation de scénario (§9.1)."""

    model_config = ConfigDict(extra="forbid")

    scenario_id: str = Field(min_length=1, max_length=64)
    as_of_date: date
    currency: Literal["XAF"] = "XAF"
    available_liquidity: Decimal = Field(ge=0, description="Liquidité disponible en FCFA")
    forecast_horizon_days: int = Field(gt=0, le=3650)
    expected_flows: list[ExpectedFlowItem] = Field(default_factory=list)
    proposed_investments: list[ProposedInvestmentItem] = Field(default_factory=list)
    constraints_version: str = Field(min_length=1, max_length=32)


class HorizonLiquidityPoint(BaseModel):
    """Point journalier ou d'échéance de la projection de liquidité."""

    model_config = ConfigDict(extra="forbid")

    horizon_day: int = Field(ge=0)
    projected_date: date
    baseline_liquidity: Decimal = Field(description="Liquidité projetée sans placement (FCFA)")
    post_investment_liquidity: Decimal = Field(
        description="Liquidité résiduelle après placement (FCFA)"
    )
    cumulative_needs: Decimal = Field(description="Besoins cumulés estimés (FCFA)")


class InvestmentMetrics(BaseModel):
    """Indicateurs synthétiques d'un scénario de placement."""

    model_config = ConfigDict(extra="forbid")

    total_invested: Decimal = Field(ge=0)
    weighted_gross_yield_pct: Decimal = Field(ge=0)
    weighted_net_yield_pct: Decimal
    total_fees: Decimal = Field(ge=0)
    residual_liquidity_end_of_horizon: Decimal


class ConstraintBreach(BaseModel):
    """Alerte ou dépassement détecté par rapport aux contraintes configurées."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=64)
    severity: Literal["info", "warning", "breach"]
    message: str = Field(min_length=1)
    metric_value: Decimal
    threshold_value: Decimal


class ScenarioResult(BaseModel):
    """Contrat de sortie standard d'une simulation de scénario (§9.1)."""

    model_config = ConfigDict(extra="forbid")

    scenario_id: str = Field(min_length=1, max_length=64)
    liquidity_by_horizon: list[HorizonLiquidityPoint]
    investment_metrics: InvestmentMetrics
    constraint_breaches: list[ConstraintBreach] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    calculation_version: str = Field(min_length=1, max_length=32)
    generated_at: datetime


class HealthResponse(BaseModel):
    """Réponse de santé du service backend."""

    status: Literal["ok"]
    app_name: str
    version: str
    environment: Literal["dev", "test", "demo"]
    synthetic_only: bool


class ContractsMetaResponse(BaseModel):
    """Métadonnées des contrats actifs exposées par /api/v1/contracts/meta."""

    contracts_version: str
    calculation_version: str
    entities: list[str]
    currency: Literal["XAF"] = "XAF"
