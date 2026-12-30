"""Point d'entrée principal de l'API FastAPI SENTINEL TREASURY & ALM."""

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.router import router as api_v1_router
from backend.app.api.schemas import HealthResponse
from backend.app.core.config import Settings, get_settings
from backend.app.decision import BriefStore


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construit l'application FastAPI configurée selon l'environnement actif."""
    cfg = settings or get_settings()
    application = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        description=(
            "API d'aide à la décision Trésorerie & ALM (données synthétiques en phase démo)."
        ),
    )

    application.state.brief_store = BriefStore()
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Sentinel-Role"],
    )

    @application.get("/health", response_model=HealthResponse, tags=["system"])
    def health(current_settings: Settings = Depends(get_settings)) -> HealthResponse:
        return HealthResponse(
            status="ok",
            app_name=current_settings.app_name,
            version=current_settings.app_version,
            environment=current_settings.environment,
            synthetic_only=current_settings.synthetic_only,
        )

    application.include_router(api_v1_router, prefix=cfg.api_prefix, tags=["v1"])
    return application


app = create_app()
