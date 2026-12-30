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
4. **Rôle technique `data_engineer`** : rôle RBAC interne réservé à l'accès aux
   couches bronze/silver du datalake (ADR 0002). Il est distinct des rôles métier
   (`admin`, `analyst`, `validator`, `auditor`, `assistant_ro`) et ne doit **jamais**
   être exposé sur un endpoint `/api/v1/*` destiné aux utilisateurs métier.
5. **Confidentialité et données** :
   - Aucune donnée réelle interne CCA Bank sans accord écrit explicite, minimisation et environnement contrôlé.
   - Les données synthétiques doivent être explicitement étiquetées (`is_synthetic = true`, provenance documentée).
   - Aucun secret, mot de passe, clé API ou donnée confidentielle dans les prompts, logs ou le dépôt Git.
   - Le dossier `docs/negociation/` est personnel et ne doit jamais être diffusé vers un dépôt partagé externe.
6. **Sécurité par défaut** : accès refusé par défaut (RBAC), journalisation d'audit sur toute action sensible (import, simulation, validation/rejet), secrets hors dépôt.

## 3. Rôles agentiques et limites d'intervention

Démarrer avec **3 agents actifs au maximum** en parallèle (`Data/Backend`, `Quant/Treasury`, `Frontend`).

| Rôle | Périmètre autorisé | Contrôle humain obligatoire |
|---|---|---|
| **Orchestrateur / Architecte** | Découpage, contrats, ADR, revue de diff, merge | Arbitrages d'architecture et validation |
| **Data Engineer** | `pipeline/lake/` (ETL/ELT bronze→silver→gold), `backend/app/data_hub/`, `backend/migrations/`, `data/synthetic/`, `data/lake/`, `schemas/`, `docs/data-contracts/` | Validation des schémas (`pandera`), lignage (`lake.lineage_event`), contrôles qualité — voir ADR 0002 et `docs/data-governance.md` |
| **Quant / Treasury** | `backend/app/liquidity/`, `backend/app/investment/`, `tests/financial/` | Revue obligatoire des formules, conventions BTA/OTA et contraintes |
| **Backend** | `backend/app/api/`, `backend/app/core/`, `backend/app/decision/`, `backend/app/audit/`, `backend/app/rag/` | Revue sécurité, RBAC et logique métier |
| **Frontend** | `frontend/src/` | Vérification des indicateurs, libellés synthétiques et UX |
| **QA / Security** | `backend/tests/`, `frontend/`, `.github/workflows/`, analyses statiques | Acceptation humaine avant merge |
| **Documentation** | `docs/`, `README.md`, `CHANGELOG.md` | Vérification d'exactitude |
| **Reviewer** (par ticket) | Lecture seule sur tout le dépôt ; aucun droit d'implémentation sur le ticket qu'il revoit | Doit être un agent/contexte **distinct de l'implémenteur du ticket** — jamais le même ; voir §4 |

## 4. Cycle de vie des tickets (obligatoire — boucle jusqu'à validation)

Chaque module ou fonctionnalité est découpé en **tickets** (cf.
`docs/agent-workflow/backlog-*.md` — ex. T1.1, T2, T4). Un ticket suit toujours le
même cycle, sans exception, et n'est jamais mergé sur la seule confiance de
l'implémenteur :

```
À faire ──► En cours (implémentation) ──► En revue (Reviewer) ──┬──► Validé (merge autorisé)
                    ▲                                           │
                    └───────────── Rejeté (motif précis) ◄──────┘
                         (on boucle jusqu'à validation)
```

1. **Cadrer la User Story** (référencer l'exigence `F01`–`F12`, le ticket du
   backlog, et la période du plan J1–J45).
2. **Fixer contrats et critères** (ACCEPTATION/TESTS du ticket — schémas
   Pydantic/OpenAPI, unités FCFA/jours/%, cas de test).
3. **Créer une tâche isolée** (branche/worktree dédié depuis `develop`, jamais
   directement sur `main`).
4. **Proposer un plan court** avant modification (fichiers autorisés,
   hors-périmètre, tests prévus).
5. **Implémenter et tester** dans le périmètre strictement autorisé du ticket.
6. **Exécuter soi-même les vérifications** (`ruff`, `black`, `mypy`, `pytest`,
   `eslint`, `vitest`) — nécessaire mais jamais suffisant pour clore le ticket.
7. **Revue indépendante obligatoire** : un agent **Reviewer distinct de
   l'implémenteur** (jamais le même agent ni le même contexte, cf. tableau §3)
   rejoue intégralement ACCEPTATION et TESTS du ticket — ré-exécution réelle
   des commandes (pas de confiance sur un résumé), lecture du diff, vérification
   du périmètre autorisé, vérification qu'aucune règle financière non taguée
   n'a été introduite (règle 1 §2).
8. **Verdict du Reviewer, consigné dans le ticket** :
   - **Validé** → le ticket passe à `Validé`, peut être mergé, est coché dans
     `docs/agent-workflow/backlog-*.md`.
   - **Rejeté** → motif précis consigné (quel critère ACCEPTATION/TESTS échoue,
     ou quelle règle est violée) ; le ticket retourne à l'étape 5 chez
     l'implémenteur. **On boucle les étapes 5-8 jusqu'à validation réelle.**
9. **Mettre à jour la documentation** (`docs/`, `CHANGELOG.md`, décisions/ADR)
   une fois, et seulement une fois, le ticket `Validé`.

**Garde-fou** : un ticket qui boucle plus de 3 fois sans validation est signalé
par le Reviewer à l'orchestrateur humain — probable signe que le ticket est mal
spécifié, pas seulement mal implémenté.

Gabarit détaillé de revue : `docs/agent-workflow/task-prompt-template.md` §3.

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
- Gouvernance de la donnée (lineage, qualité, contrats, catalogue) : `docs/data-governance.md`, `docs/data-catalog.md`, `docs/data-contracts/`
- Environnements, CI/CD et trajectoire de mise en production : `docs/adr/0003-environnements-cicd-et-mise-en-production.md`, `docs/release-process.md`
- Modèle de prompt de tâche : `docs/agent-workflow/task-prompt-template.md`
- Backlog instancié du démonstrateur J3-J10 (7 tâches prêtes à dispatcher) :
  `docs/agent-workflow/backlog-demonstrateur-j1-j10.md`
- Registre des décisions : `docs/decision-register.md`
