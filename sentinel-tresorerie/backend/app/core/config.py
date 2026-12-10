"""Configuration typée par environnement (dev, test, demo)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Paramètres d'exécution chargés depuis l'environnement sans secret codé en dur."""

    model_config = SettingsConfigDict(
        env_prefix="SENTINEL_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SENTINEL TREASURY & ALM"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    environment: Literal["dev", "test", "demo"] = "demo"
    synthetic_only: bool = True
    database_url: str = Field(
        default="postgresql+psycopg2://sentinel:sentinel@localhost:5432/sentinel_tresorerie"
    )
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    calculation_version: str = "0.1.0"
    contracts_version: str = "1.0.0"


@lru_cache
def get_settings() -> Settings:
    """Retourne l'instance mise en cache de la configuration."""
    return Settings()
