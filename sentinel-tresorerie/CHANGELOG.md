# Changelog

Format basé sur [Keep a Changelog](https://keepachangelog.com/fr/1.0.0/).

## [Non publié]

### Ajouté
- Gouvernance et méthode de développement agentique (`AGENTS.md`, `docs/agent-workflow/task-prompt-template.md`, `docs/decision-register.md`).
- Documentation alignée sur le document de cadrage v1.0 (4 déc. 2026) : `docs/functional-spec.md`, `docs/glossary.md`, `docs/architecture/overview.md`, `docs/data-dictionary.md`, `docs/api-contracts.md`, `docs/adr/0001-architecture-fastapi-et-separation-bms.md`.
- Socle backend FastAPI (`backend/app/{api,core,data_hub,liquidity,investment,decision,rag,audit}`), contrats Pydantic (`ScenarioInput`, `ScenarioResult`), RBAC refusé par défaut et tests (`backend/tests/test_health_and_contracts.py`).
- Export automatisé des schémas JSON Schema et OpenAPI dans `schemas/` (`scripts/export_schemas.py`).
- Profils d'environnement `infra/{dev,test,demo}.env.example` et répertoire `data/synthetic/`.
- Structure initiale BMS/MSVT conservée dans `pipeline/`, `modeles/`, `migrations/`, `docker-compose.yml`, `data/reference/`.

### Modifié
- Migration du squelette `interface/` vers `frontend/src/{pages,components,features,services}` avec proxy Vite pointant vers FastAPI (`http://localhost:8000`).
- Mise à jour de `requirements.txt`, `pyproject.toml`, `.pre-commit-config.yaml`, `setup.sh` et `.github/workflows/ci.yml` pour le socle unifié Python/FastAPI + Frontend React/TypeScript.

### Supprimé
- Squelette minimal Node.js/Express (`api/`) remplacé par `backend/` (FastAPI) selon ADR 0001.
