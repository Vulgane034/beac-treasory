# SENTINEL TREASURY & ALM

Outil d'aide à la décision pour la direction de trésorerie (Liquidity & Investment Decision Intelligence) : structuration des positions, échéances, projections de liquidité, scénarios de placement BTA/OTA et génération de fiches de décision explicables.

> **Avertissement (phase démonstrateur & MVP)** : le démonstrateur initial (J1–J10) repose exclusivement sur des **données synthétiques** et des **hypothèses illustratives**. Aucun accès ni donnée interne CCA Bank n'est présumé. Aucune recommandation ne constitue un ordre ni une décision autonome.

## Règles du projet

Consulter impérativement [AGENTS.md](./AGENTS.md) avant toute contribution ou exécution de tâche agentique.

Principes clés :
1. **Décision assistée, jamais autonome** : calcul déterministe avant IA générative, validation humaine obligatoire.
2. **Séparation BMS / Treasury** : SENTINEL BMS reste la couche de contexte macro-financier ; les modèles macro ne sont jamais transposés automatiquement aux données bancaires.
3. **Traçabilité et sécurité** : RBAC refusé par défaut, journal d'audit complet, aucun secret ni donnée réelle non autorisée dans le dépôt.

## Structure du dépôt

```text
sentinel-treasury/
├── AGENTS.md                       # Règles de gouvernance et cycle de travail agentique
├── README.md                       # Présentation générale et démarrage
├── docs/
│   ├── functional-spec.md          # Cahier d'analyse fonctionnelle (F01–F12) et plan MVP J1–J45
│   ├── glossary.md                 # Glossaire Trésorerie, ALM et MSVT CEMAC
│   ├── architecture/overview.md    # Architecture 5 blocs + socle technique
│   ├── data-dictionary.md          # Dictionnaire des entités initiales
│   ├── api-contracts.md            # Contrats inter-agents (ScenarioInput / ScenarioResult) et API
│   ├── adr/                        # Architecture Decision Records
│   ├── agent-workflow/             # Gabarits de prompts et checklists de revue
│   ├── decision-register.md        # Registre des décisions (§15 cadrage 4 déc. 2026)
│   ├── handoff-inputs/             # Notes de transfert antérieures (référence)
│   ├── metier/                     # Questions de découverte et points à valider
│   └── negociation/                # Dossier personnel (exclu de tout partage externe)
├── backend/
│   ├── app/
│   │   ├── api/                    # Routeurs FastAPI versionnés (/api/v1) et schémas
│   │   ├── core/                   # Configuration, sécurité, RBAC, logging
│   │   ├── data_hub/               # Ingestion CSV/XLSX, normalisation, qualité
│   │   ├── liquidity/              # Position, cash-flow ladder, prévisions J+1/J+7/J+30, stress
│   │   ├── investment/             # Catalogue BTA/OTA, calculs déterministes
│   │   ├── decision/               # Comparaison, contraintes, fiches explicables
│   │   ├── rag/                    # Assistant documentaire contrôlé (optionnel sans corpus)
│   │   └── audit/                  # Journalisation d'audit et traçabilité
│   ├── migrations/                 # Migrations Alembic (domaine Treasury & ALM)
│   └── tests/                      # Tests unitaires, contrats, intégration et sécurité
├── frontend/
│   └── src/
│       ├── pages/                  # Vues du Decision & Risk Cockpit
│       ├── components/             # Composants UI réutilisables
│       ├── features/               # Modules fonctionnels (liquidité, placements, fiches)
│       └── services/               # Client API typé
├── data/
│   ├── reference/                  # Référentiels CEMAC (pays, maturités BTA/OTA)
│   ├── synthetic/                  # Jeux de données synthétiques documentés et reproductibles
│   ├── raw/                        # Données brutes non versionnées (.gitignore)
│   └── processed/                  # Données nettoyées non versionnées
├── schemas/                        # Schémas JSON Schema / OpenAPI de référence
├── scripts/                        # Utilitaires (export schémas, seed synthétique)
├── infra/                          # Configurations d'environnement (dev, test, demo)
├── pipeline/ & modeles/            # Couche historique MSVT / BMS (contexte macro)
└── .github/workflows/              # CI (lint, typage, tests Python & Frontend)
```

## Voir la démonstration sur son poste

Il faut Python 3.12 ou 3.13 et Node.js 22. Ni Docker ni PostgreSQL : le jeu fictif est chargé
dans une base temporaire, effacée à l'arrêt. Sous Windows, dans PowerShell, à la racine du projet :

```powershell
# Une seule fois
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements-api.txt pandas==3.0.5 pandera==0.36.0
cd frontend; npm ci; npm run build; cd ..

# À chaque démonstration
.venv\Scripts\python -m scripts.demo
```

Ouvrir ensuite <http://localhost:8000>. Sous Linux ou macOS, remplacer `py` par `python3` et
`.venv\Scripts\python` par `.venv/bin/python`.

## Démarrage rapide (environnement local)

```bash
# Backend FastAPI (après installation des dépendances)
uvicorn backend.app.main:app --reload --port 8000

# Frontend React + Vite
cd frontend && npm run dev
```

## Qualité et tests

```bash
black --check .
ruff check .
mypy backend pipeline modeles
pytest
cd frontend && npm run lint && npm test && npm run build
```
