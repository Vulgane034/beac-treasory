# Architecture — SENTINEL TREASURY & ALM

## 1. Vue d'ensemble (5 blocs + socle)

```text
[Sources : CSV/XLSX, Données synthétiques, Contexte BMS validé]
                          │
                          ▼
             [1. Treasury Data Hub]
     Ingestion • Validation • Normalisation • PostgreSQL
                          │
            ┌─────────────┴─────────────┐
            ▼                           ▼
[2. Liquidity Intelligence]   [3. Treasury Investment Engine]
Positions • Flux • Prévisions BTA/OTA • Calculs déterministes
Stress • Baselines            Rendement net • Liquidité résiduelle
            └─────────────┬─────────────┘
                          ▼
             [4. Decision & Risk Cockpit]
       Comparaison • Contraintes • Fiche explicable
                          │
       ┌──────────────────┼──────────────────┐
       ▼                  ▼                  ▼
  [Cockpit UI]     [5. Assistant RAG]   [Audit & RBAC]
 React + TS      Docs autorisés (opt.)  Traçabilité • Logs
                          │
                          ▼
         [Socle d'exécution et de contrôle]
   FastAPI • Pydantic • Tests • CI/CD • Secrets • Sauvegardes
```

## 2. Relation avec SENTINEL BMS

- **SENTINEL BMS** (`pipeline/`, `modeles/`) est conservé comme couche de contexte macro-financier CEMAC (adjudications publiques, courbes, TIAO).
- **Règle d'isolation** : BMS n'alimente `SENTINEL TREASURY` que via des indicateurs/scénarios pertinents et explicitement validés. Aucun modèle macroéconomique BMS n'est appliqué automatiquement à la liquidité interne d'une banque.

## 3. Découpage du backend (`backend/app/`)

| Module | Responsabilité |
|---|---|
| `core/` | Configuration typée (`dev`/`test`/`demo`), sécurité, RBAC, journalisation structurée |
| `data_hub/` | Ingestion CSV/XLSX, contrôles qualité, provenance, chargement des jeux synthétiques |
| `liquidity/` | Position de départ, flux nets, prévisions J+1/J+7/J+30, échéances, scénarios de stress |
| `investment/` | Catalogue BTA/OTA, formules déterministes isolées, frais/financement, liquidité résiduelle |
| `decision/` | Comparaison de scénarios, vérification de contraintes, génération de `DecisionBrief`, workflow de validation |
| `audit/` | Journal immuable des actions utilisateurs (imports, simulations, validations/rejets) |
| `rag/` | Index documentaire local optionnel, filtré par rôle et avec citations (différé sans corpus autorisé) |
| `api/` | Endpoints FastAPI versionnés `/api/v1`, contrats Pydantic et génération OpenAPI |

## 4. Choix techniques

| Couche | Technologie |
|---|---|
| Frontend | React + TypeScript + Vite + Tailwind + Recharts |
| API | Python 3.12+ / FastAPI / Pydantic v2 / OpenAPI |
| Base de données | PostgreSQL 16 + SQLAlchemy 2 + Alembic |
| Calcul | Python / Decimal / Pandas / NumPy (fonctions financières pures et isolées) |
| Infrastructure | Docker Compose + profils `dev`, `test`, `demo` |
| CI/CD | GitHub Actions (`black`, `ruff`, `mypy`, `pytest`, `eslint`, `vitest`, `vite build`) |
