"""Exporte les schémas JSON Schema des contrats et la spécification OpenAPI dans schemas/."""

import json
from pathlib import Path

from backend.app.api.schemas import ScenarioInput, ScenarioResult
from backend.app.main import create_app

ROOT_DIR = Path(__file__).resolve().parents[1]
SCHEMAS_DIR = ROOT_DIR / "schemas"


def export_all() -> None:
    """Écrit scenario_input.schema.json, scenario_result.schema.json et openapi.json."""
    SCHEMAS_DIR.mkdir(parents=True, exist_ok=True)

    (SCHEMAS_DIR / "scenario_input.schema.json").write_text(
        json.dumps(ScenarioInput.model_json_schema(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (SCHEMAS_DIR / "scenario_result.schema.json").write_text(
        json.dumps(ScenarioResult.model_json_schema(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    app = create_app()
    (SCHEMAS_DIR / "openapi.json").write_text(
        json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    export_all()
