# AGENTS.md — Règles de développement agentique (SENTINEL TREASURY & ALM)

Ce document s'impose à **tout agent IA** et contributeur intervenant sur le dépôt `sentinel-tresorerie`.

## 1. Mission et posture produit

- **Produit** : SENTINEL TREASURY & ALM — outil d'aide à la décision pour la direction de trésorerie (cible initiale : démonstrateur sur données synthétiques à J10, consolidation MVP à J45).
- **Couche macro (BMS)** : conservée comme contexte macro-financier ; les modèles macro BMS ne sont **jamais** transposés automatiquement aux données bancaires internes.
- **Décision assistée, jamais autonome** : toute recommandation ou fiche de décision reste soumise à revue et validation humaine. Aucun ordre automatique ni connexion Core Banking.

## 2. Règles non négociables

1. **Aucune invention financière ou réglementaire** : ne jamais inventer de formule de marché, convention de décompte de jours, limite interne, ratio COBAC ou taux/position. Toute hypothèse provisoire doit être explicitement marquée `HYPOTHESE_DEMO` / `A_VALIDER_METIER`.
2. **Calculs déterministes avant IA générative** : les calculs financiers (`investment`), projections de liquidité (`liquidity`) et contrôles de contraintes (`decision`) sont déterministes, isolés et couverts par des cas de référence indépendants.
3. **Contrats figés** : ne pas modifier les schémas `ScenarioInput`, `ScenarioResult`, le schéma SQL ou les contrats OpenAPI sans ADR / validation de l'orchestrateur humain.
4. **Confidentialité et données** :
   - Aucune donnée réelle interne CCA Bank sans accord écrit explicite, minimisation et environnement contrôlé.
   - Les données synthétiques doivent être explicitement étiquetées (`is_synthetic = true`, provenance documentée).
   - Aucun secret, mot de passe, clé API ou donnée confidentielle dans les prompts, logs ou le dépôt Git.
   - Le dossier `docs/negociation/` est personnel et ne doit jamais être diffusé vers un dépôt partagé externe.
5. **Sécurité par défaut** : accès refusé par défaut (RBAC), journalisation d'audit sur toute action sensible (import, simulation, validation/rejet), secrets hors dépôt.

## 3. Rôles agentiques et limites d'intervention

Démarrer avec **3 agents actifs au maximum** en parallèle (`Data/Backend`, `Quant/Treasury`, `Frontend`).

| Rôle | Périmètre autorisé | Contrôle humain obligatoire |
|---|---|---|
| **Orchestrateur / Architecte** | Découpage, contrats, ADR, revue de diff, merge | Arbitrages d'architecture et validation |
| **Data Engineer** | `backend/app/data_hub/`, `backend/migrations/`, `data/synthetic/`, `schemas/` | Validation des schémas et contrôles qualité |
| **Quant / Treasury** | `backend/app/liquidity/`, `backend/app/investment/`, `tests/financial/` | Revue obligatoire des formules, conventions BTA/OTA et contraintes |
| **Backend** | `backend/app/api/`, `backend/app/core/`, `backend/app/decision/`, `backend/app/audit/`, `backend/app/rag/` | Revue sécurité, RBAC et logique métier |
| **Frontend** | `frontend/src/` | Vérification des indicateurs, libellés synthétiques et UX |
| **QA / Security** | `backend/tests/`, `frontend/`, `.github/workflows/`, analyses statiques | Acceptation humaine avant merge |
| **Documentation** | `docs/`, `README.md`, `CHANGELOG.md` | Vérification d'exactitude |

## 4. Cycle de travail obligatoire

1. **Cadrer la User Story** (référencer l'exigence `F01`–`F12` et la période du plan J1–J45).
2. **Fixer contrats et critères** (schémas Pydantic/OpenAPI, unités FCFA/jours/%, cas de test).
3. **Créer une tâche isolée** (branche/worktree dédié depuis `develop`, jamais directement sur `main`).
4. **Proposer un plan court** avant modification (fichiers autorisés, hors-périmètre, tests prévus).
5. **Implémenter et tester** dans le périmètre strictement autorisé.
6. **Relire le diff et exécuter les vérifications indépendamment** (`ruff`, `black`, `mypy`, `pytest`, `eslint`, `vitest`).
7. **Approuver / corriger / rejeter** (validation humaine de toute règle financière).
8. **Mettre à jour la documentation** (`docs/`, `CHANGELOG.md`, journal des décisions / ADR).

## 5. Conventions techniques

- **Langue** : documentation, commentaires métier et UI en français ; identifiants de code, schémas JSON/OpenAPI et symboles Python/TypeScript en anglais (ou alignés sur les contrats `ScenarioInput` / `ScenarioResult`).
- **Unités explicites** : montants en `FCFA` (`NUMERIC(18, 2)` en base, `Decimal` pour les calculs financiers critiques), taux en pourcentage décimal explicite (préciser `%` vs fraction dans chaque champ), durées en `jours` (`days`).
- **Commandes de vérification** :
  - Python : `black --check .`, `ruff check .`, `mypy backend pipeline modeles`, `pytest`
  - Frontend : `cd frontend && npm run lint && npm test && npm run build`

## 6. Références clés du dépôt

- Spécification fonctionnelle : `docs/functional-spec.md`
- Glossaire : `docs/glossary.md`
- Architecture : `docs/architecture/overview.md`
- Dictionnaire de données : `docs/data-dictionary.md`
- Contrats API & inter-agents : `docs/api-contracts.md` et `schemas/`
- Décisions d'architecture (ADR) : `docs/adr/`
- Modèle de prompt de tâche : `docs/agent-workflow/task-prompt-template.md`
- Registre des décisions : `docs/decision-register.md`
