# ADR 0002 — Datalake médaillon (bronze/silver/gold), ETL/ELT batch-first et gouvernance de la donnée

- **Date** : 2026-12-11
- **Statut** : Accepté
- **Référence** : Document de cadrage v1.0 (§3.1 Treasury Data Hub, §6, §9), `AGENTS.md`,
  demande explicite de structuration du volet Data Engineer (lineage, qualité,
  contrats, gouvernance, batch et/ou streaming)

## Contexte

Le cadrage initial (§3.1) décrit le Treasury Data Hub comme une simple ingestion
CSV/XLSX avec contrôles qualité (F01/F02) — suffisant pour un démonstrateur sur
données synthétiques, mais insuffisant pour garantir, à mesure que des sources
réelles (BEAC, Trésors nationaux, éventuellement données internes CCA sous accord)
viendront s'ajouter : la **traçabilité de bout en bout (lineage)**, la **qualité
exécutable et non contournable**, des **contrats de données explicites et versionnés**
entre couches, et une **gouvernance** (propriétaire, classification, rétention,
habilitation) cohérente avec le RBAC déjà en place côté API.

Il a été demandé de structurer ce volet selon une architecture **médaillon**
(bronze/silver/gold), avec des pipelines **ETL/ELT capables de batch et/ou
streaming**.

## Décision

1. **Architecture médaillon à 3 couches**, implémentée dans PostgreSQL via des
   schémas dédiés + un stockage fichier immuable pour le bronze :

   | Couche | Rôle | Stockage | Mutabilité |
   |---|---|---|---|
   | **Bronze** | Landing brut, tel que reçu, intact | Fichiers (`data/lake/bronze/<source>/<lot>/...`) + registre Postgres `lake.bronze_registry` (checksum, taille, horodatage, lot) | Write-once, jamais modifié ni supprimé |
   | **Silver** | Données typées, dédupliquées, conformes à un contrat versionné | Schéma Postgres `silver` (tables `silver.cash_flow`, `silver.cash_position`, `silver.instrument`, ...) + `silver.quarantine` pour les rejets | Réécriture contrôlée par lot (idempotent) |
   | **Gold** | Agrégats prêts pour l'usage métier — correspond exactement aux entités déjà définies dans `docs/data-dictionary.md` | Schéma Postgres `gold` (ce que `backend/app/data_hub` expose aujourd'hui à `liquidity`/`investment`) | Reconstruit depuis silver, jamais la source de vérité elle-même |

   **Gold ne change pas de contenu** : c'est la couche déjà spécifiée (CashPosition,
   CashFlow, Instrument...). Bronze et Silver sont des couches **nouvelles, en
   amont**, qui n'affectent ni `ScenarioInput`/`ScenarioResult` ni l'API publique.

2. **ETL/ELT batch-first, interface prête pour le streaming.** Une interface
   d'ingestion unique (`pipeline.lake.LakeSource`, protocole Python) est définie
   avec deux familles d'implémentations :
   - **Batch (livré maintenant)** : fichiers CSV/XLSX déposés, ou appels API en
     polling (ex. BEAC) — orchestration par scripts Python idempotents, exécutables
     en CLI ou programmés (cron/APScheduler, cf. le pipeline MSVT existant qui fait
     déjà ce choix).
   - **Streaming (adaptateur documenté, non implémenté sans validation métier)** :
     la même interface (`subscribe_stream()`) pourrait être satisfaite par Kafka/
     Redpanda ou un webhook, **uniquement si une source réellement temps réel est
     validée avec la Trésorerie** — cohérent avec le principe du cadrage « ne pas
     construire avant validation métier » et le risque recensé « Surcomplexité IA »
     (§11 du cadrage). Tant qu'aucune source temps réel n'est validée, seul le
     batch est implémenté.

3. **Data lineage** : une table `lake.lineage_event` (event_id, dataset, layer,
   operation [ingest/validate/transform/publish], upstream_ref, batch_id,
   row_count, checksum, actor, started_at, finished_at, status) enregistre chaque
   opération de chaque couche, corrélée par `batch_id` avec les logs structurés
   (`structlog`, déjà en place dans `pipeline/common/logging.py`). Pas d'outil
   externe (OpenLineage/Marquez) tant que le volume ne le justifie pas — extension
   possible sans changer le modèle de `lineage_event`.

4. **Data quality / data contracts** : chaque flux Bronze→Silver est validé contre
   un schéma **`pandera`** versionné (léger, natif pandas, lisible comme contrat de
   code). Un contrat de donnée documentaire accompagne chaque schéma
   (`docs/data-contracts/<dataset>.md` : propriétaire, version, fréquence,
   classification, compatibilité, consommateurs). Toute violation produit un rejet
   en quarantaine avec raison explicite — jamais un échec silencieux (cohérent avec
   F02 déjà spécifié).

5. **Data gouvernance** : un catalogue léger (`docs/data-catalog.md`) liste chaque
   dataset avec propriétaire, couche, classification (`synthetique` / `interne` /
   `confidentiel`), politique de rétention. L'accès à Bronze est restreint (rôles
   `admin`/`data_engineer` — nouveau rôle technique à ajouter au RBAC existant
   uniquement pour cet usage interne, **jamais exposé par l'API publique**) ; Gold
   reste accessible aux rôles métier déjà définis (`analyst`, `validator`,
   `auditor`) via les contrats API déjà figés.

## Conséquences

- **Positives** : séparation claire entre donnée brute non garantie (bronze),
  donnée validée (silver, point unique de contrôle qualité) et donnée exposée au
  métier (gold, déjà stable) ; traçabilité complète d'un chiffre depuis sa source
  jusqu'à l'API ; extensible au streaming sans ré-architecturer si une source
  temps réel est un jour validée ; aucun impact sur les contrats `ScenarioInput`/
  `ScenarioResult` déjà figés.
- **Points d'attention** :
  - Volume de travail accru pour le lot Data Engineer du démonstrateur (voir
    `docs/agent-workflow/backlog-demonstrateur-j1-j10.md`, tâches T1.1-T1.4) —
    reste cependant exécutable en batch simple pour des fichiers synthétiques de
    taille démo.
  - Nouvelle dépendance `pandera` à ajouter à `requirements.txt`.
  - Le rôle technique `data_engineer` est un ajout **interne** au RBAC (accès
    bronze/silver uniquement) : il ne doit jamais être confondu avec les rôles
    métier de `docs/functional-spec.md` §2, ni exposé sur les endpoints
    `/api/v1/*` déjà définis.
  - Le streaming reste explicitement **hors périmètre tant que non validé** : ne
    pas provisionner Kafka/Redpanda dans `docker-compose.yml` sans décision
    explicite ultérieure (ADR dédié).
