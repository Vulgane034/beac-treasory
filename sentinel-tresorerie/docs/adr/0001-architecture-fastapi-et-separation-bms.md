# ADR 0001 — Socle FastAPI pour Treasury & ALM et séparation de SENTINEL BMS

- **Date** : 2026-12-09
- **Statut** : Accepté
- **Référence** : Document de cadrage v1.0 (4 décembre 2026), §1, §6, §9

## Contexte

Le dépôt initial (`2026-12-01`) comportait un squelette d'API REST sous `Node.js / Express / TypeScript` (`api/`) destiné à exposer des données publiques MSVT (calendriers et résultats d'adjudication), tandis que les pipelines et modèles restaient en Python (`pipeline/`, `modeles/`).

Le document de cadrage du 4 décembre 2026 recentre le démonstrateur J10 et le MVP J45 sur l'aide à la décision en trésorerie et ALM (`Liquidity Intelligence Engine`, `Treasury Investment Engine`, `Decision & Risk Cockpit`) avec :
- des contrats Pydantic/OpenAPI stricts partagés avec les calculs déterministes Python/Pandas/NumPy ;
- un socle unifié Python (`FastAPI` + `Pydantic` + `SQLAlchemy` + `Alembic` + `pytest`) ;
- une séparation claire entre la couche macro historique (BMS) et le produit opérationnel Treasury.

## Décision

1. Adopter **Python / FastAPI / Pydantic v2 / OpenAPI** dans `backend/app/` pour l'API et les moteurs métier (`data_hub`, `liquidity`, `investment`, `decision`, `rag`, `audit`).
2. Remplacer le squelette Node.js minimal (`api/src/logger.ts`, 7 lignes) par `backend/` et renommer/structurer le squelette React `interface/` en `frontend/src/{pages,components,features,services}` pointant vers FastAPI.
3. Conserver `pipeline/` et `modeles/` comme couche historique de contexte macro-financier (BMS / MSVT), sans couplage automatique avec les calculs internes de liquidité.

## Conséquences

- **Positives** : un seul langage pour les moteurs quantitatifs, les contrats Pydantic, l'OpenAPI généré et les tests (`pytest`) ; cohérence directe avec les contrats `ScenarioInput` / `ScenarioResult`.
- **Points d'attention** : la CI passe d'un job Node API à un job Python unifié (`backend`, `pipeline`, `modeles`) plus un job `frontend`.
