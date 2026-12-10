"""Routeurs versionnés (/api/v1) pour le socle SENTINEL TREASURY & ALM."""

from fastapi import APIRouter, Depends

from backend.app.api.schemas import ContractsMetaResponse
from backend.app.core.config import Settings, get_settings
from backend.app.core.security import Role, require_roles

router = APIRouter()


@router.get(
    "/contracts/meta",
    response_model=ContractsMetaResponse,
    summary="Métadonnées des contrats et versions actives",
)
def get_contracts_meta(
    _role: Role = Depends(
        require_roles(Role.ADMIN, Role.ANALYST, Role.VALIDATOR, Role.AUDITOR)
    ),
    settings: Settings = Depends(get_settings),
) -> ContractsMetaResponse:
    """Expose la version des contrats inter-agents et les entités du domaine."""
    return ContractsMetaResponse(
        contracts_version=settings.contracts_version,
        calculation_version=settings.calculation_version,
        entities=[
            "CashPosition",
            "CashFlow",
            "Maturity",
            "Instrument",
            "Scenario",
            "Constraint",
            "Forecast",
            "DecisionBrief",
        ],
    )
