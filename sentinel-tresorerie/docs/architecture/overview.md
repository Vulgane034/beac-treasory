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

## 1bis. Treasury Data Hub — architecture médaillon (ADR 0002)

```text
[Sources : CSV/XLSX, API polling, (streaming — adaptateur futur, non activé)]
                          │
                          ▼
   ┌───────────────────────────────────────────────────┐
   │  BRONZE   fichiers bruts immuables + lake.bronze_registry (checksum, lot)
   └───────────────────────────────────────────────────┘
                          │  validate (pandera, contrats docs/data-contracts/)
                          ▼
   ┌───────────────────────────────────────────────────┐
   │  SILVER   schéma Postgres `silver.*` + silver.quarantine (rejets motivés)
   └───────────────────────────────────────────────────┘
                          │  transform/publish
                          ▼
   ┌───────────────────────────────────────────────────┐
   │  GOLD     schéma Postgres `gold.*` == entités docs/data-dictionary.md
   │           (CashPosition, CashFlow, Instrument) — ce que data_hub expose
   └───────────────────────────────────────────────────┘
                          │
                          ▼
             [2. Liquidity] / [3. Investment] (inchangés)
```

Chaque étape (ingest/validate/transform/publish) écrit un `lake.lineage_event`
(voir `docs/data-governance.md` §1). Le batch est l'implémentation livrée pour la
démo ; le streaming est un point d'extension documenté (ADR 0002), non implémenté
tant qu'aucune source temps réel n'est validée avec le métier.

## 2. Relation avec SENTINEL BMS

- **SENTINEL BMS** (`pipeline/`, `modeles/`) est conservé comme couche de contexte macro-financier CEMAC (adjudications publiques, courbes, TIAO).
- **Règle d'isolation** : BMS n'alimente `SENTINEL TREASURY` que via des indicateurs/scénarios pertinents et explicitement validés. Aucun modèle macroéconomique BMS n'est appliqué automatiquement à la liquidité interne d'une banque.

## 3. Découpage du backend (`backend/app/`)

| Module | Responsabilité |
|---|---|
| `core/` | Configuration typée (`dev`/`test`/`demo`), sécurité, RBAC, journalisation structurée |
| `data_hub/` | Lecture de la couche `gold` (datalake médaillon, voir §1bis) et exposition aux moteurs liquidity/investment |
| `pipeline/lake/` | ETL/ELT batch bronze→silver→gold, contrats `pandera`, lignage (`lake.lineage_event`) — voir ADR 0002 et `docs/data-governance.md` |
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
| Infrastructure | Docker Compose (`postgres`, `backend`, `frontend` + profil `phase3`) ; environnements `dev`/`test`/`demo`/`staging` (`production` gated — ADR 0003) |
| CI/CD | GitHub Actions : CI (`black`, `ruff`, `mypy`, `pytest`, `eslint`, `vitest`, `vite build`) + CD (`build-images` : 3 images Docker versionnées, cf. `docs/release-process.md`) |
