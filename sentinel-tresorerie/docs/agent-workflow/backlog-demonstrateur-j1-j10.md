# Backlog agentique — Démonstrateur J3–J10

Référence : document de cadrage v1.0 (4 déc. 2026) §7-9, `AGENTS.md`,
`docs/agent-workflow/task-prompt-template.md`, `docs/functional-spec.md`,
`docs/data-dictionary.md`, `docs/api-contracts.md`.

Le socle (J1–J2) est posé : `AGENTS.md`, contrats `ScenarioInput`/`ScenarioResult`
(`backend/app/api/schemas.py`), FastAPI minimal (`/health`, `/api/v1/contracts/meta`,
RBAC refusé par défaut), ADR 0001, docs de cadrage, frontend socle. **Les modules
métier `data_hub/`, `liquidity/`, `investment/`, `decision/` sont encore des stubs
vides.** Ce backlog instancie les tâches du démonstrateur (F01–F03, F05–F07, F09)
pour une démo bout-en-bout au jour 10, chacune au format §9.2.

Depuis l'ADR 0002, le volet Data Engineer est structuré en datalake médaillon
(bronze/silver/gold, lignage, contrats `pandera`, gouvernance — voir
`docs/data-governance.md`). La tâche T1 est donc scindée en **T1.1/T1.2/T1.3**
(une couche chacune) ; T2/T3 consomment exclusivement la couche **gold**, jamais
bronze/silver directement.

**Ordonnancement** (règle « 3 agents actifs max », §8) :

```
T1.1 Bronze ─► T1.2 Silver ─► T1.3 Gold ──┐
                                T2 (Quant/Investment) ─┼─► T4 (Backend/Decision) ─► T5 (Frontend) ─► T6 (QA) ─► T7 (Doc)
                                T3 (Quant/Liquidity)  ──┘
```

T1.1→T1.2→T1.3 sont séquentielles (même agent Data Engineer, un seul fil car
dépendance stricte couche par couche). Vague 1 (parallèle, ≤3 agents actifs) :
Data Engineer sur T1.1→T1.3, en parallèle T2 et T3 démarrent sur des fixtures de
test locales (sans attendre gold) puis se branchent sur la sortie réelle de T1.3
dès qu'elle est livrée. Vague 2 : T4. Vague 3 : T5 + T6 (QA peut démarrer dès T1.1
sur les cas de référence indépendants). Vague 4 : T7.

## Chaque tâche ci-dessous est un ticket (AGENTS.md §4)

Chaque T*.* est un **ticket** suivant le cycle obligatoire :
`À faire → En cours (implémentation) → En revue (Reviewer) → Validé | Rejeté`.

- L'implémenteur exécute le prompt de tâche tel que décrit ci-dessous.
- Un **Reviewer distinct de l'implémenteur** applique ensuite le gabarit de
  revue (`docs/agent-workflow/task-prompt-template.md` §3) : il ré-exécute
  lui-même ACCEPTATION et TESTS, jamais sur la seule foi du LIVRABLE rendu.
- **Rejeté** → le ticket retourne à l'étape « Implémenter » avec le motif
  précis du Reviewer ; on boucle jusqu'à **Validé**. Aucun ticket n'est coché
  dans la section Suivi, ni mergé, tant que le Reviewer n'a pas rendu
  `Validé`.
- Un ticket qui boucle plus de 3 fois sans validation est signalé à
  l'orchestrateur humain (probable mauvaise spécification du ticket).

**QA/Security (T6) ≠ Reviewer** : T6 est un ticket à part entière (production de
cas de référence indépendants et de gating CI), avec son propre livrable. Le
rôle **Reviewer** est transverse : il s'applique à **tous** les tickets
ci-dessous, T6 inclus — un agent QA/Security peut agir comme Reviewer d'un
autre ticket (T1.x, T2-T5, T7), mais jamais comme Reviewer de son propre
ticket.

---

## T1.1 — Data Engineer : couche Bronze (landing batch + registre + lignage)

```
RÔLE : Data Engineer
CONTEXTE : Lire AGENTS.md (périmètre Data Engineer), ADR 0002, docs/data-governance.md
§1 (lineage), docs/data-catalog.md. Première étape du datalake médaillon — aucune
dépendance amont.

OBJECTIF UNIQUE : Implémenter l'ingestion batch Bronze (data/synthetic/ → data/lake/bronze/)
avec registre des fichiers et journal de lignage, pour les 3 datasets du catalogue
(treasury_cash_flow, treasury_cash_position, treasury_instrument_catalog).

PÉRIMÈTRE AUTORISÉ :
- pipeline/lake/bronze_ingest.py, pipeline/lake/interfaces.py (protocole LakeSource)
- pipeline/lake/catalog.py (validation du dataset — brique minimale nécessaire à
  bronze_ingest.py, clarifié ici suite à la revue : à l'origine non énuméré
  explicitement, ce qui a été signalé comme un écart de périmètre lors du 1er
  passage en revue)
- pipeline/lake/models.py (modèles `lake.bronze_registry`/`lake.lineage_event` —
  même clarification)
- data/lake/bronze/ (répertoire de sortie)
- Migration Alembic ajoutant le schéma `lake` (lake.bronze_registry, lake.lineage_event)
- pipeline/tests/ (choix tranché après revue : **pipeline/tests/**, pas
  backend/tests/ — pipeline/lake n'est pas un concern `backend/app`)

**Explicitement HORS de ce ticket** (périmètre de T1.2, à ne pas anticiper ici) :
- `docs/data-contracts/treasury_cash_position.md`, `docs/data-contracts/treasury_instrument_catalog.md`
- Toute mise à jour de `docs/data-catalog.md` au-delà de ce qui existe déjà

HORS PÉRIMÈTRE :
- Pas de validation de schéma/qualité (relève de T1.2/silver) : Bronze reçoit les
  fichiers tels quels, sans les modifier.
- Pas d'implémentation streaming : définir le protocole `LakeSource` avec une méthode
  `subscribe_stream()` qui lève `NotImplementedError` et renvoie vers ADR 0002
  (point d'extension documenté, non activé).
- Ne pas toucher aux contrats ScenarioInput/ScenarioResult.

CONNAISSANCE MÉTIER / GOUVERNANCE À RESPECTER :
- Immutabilité : un fichier déposé dans data/lake/bronze/<source>/<lot>/ n'est
  JAMAIS réécrit ni supprimé après son enregistrement dans lake.bronze_registry.
- lake.bronze_registry (par fichier) : chemin, checksum (MD5 ou SHA-256), taille,
  dataset logique (référence au catalogue docs/data-catalog.md), batch_id,
  horodatage de dépôt.
- lake.lineage_event (cf. docs/data-governance.md §1) : un événement
  `operation=ingest, layer=bronze` par fichier traité (pas par lot — un lot de
  N fichiers produit N lineage_event, chacun avec le checksum de CE fichier),
  corrélé par batch_id aux logs structurés (`pipeline/common/logging.py`).
- Toute source non présente dans docs/data-catalog.md est refusée explicitement
  (erreur claire, jamais une ingestion silencieuse d'une source non cataloguée).
- Contrainte d'unicité **composite** `(dataset, checksum)`, jamais une unicité
  globale sur le seul checksum : deux datasets différents peuvent légitimement
  partager un fichier de contenu identique.
- Un échec sur un fichier d'un lot multi-fichiers ne doit **jamais** invalider
  ni laisser orphelin un fichier déjà traité avec succès dans le même lot —
  chaque fichier est une unité de travail indépendante (copie + registre +
  lignage + commit). Le statut global du lot (`lake.lineage_event`-friendly :
  `success`/`partial`/`failed`) reflète le mélange réussites/échecs.

ACCEPTATION :
- `pipeline.lake.bronze_ingest.ingest_batch(dataset: str, source_path: Path) -> BronzeIngestResult`
  dépose le(s) fichier(s) sous data/lake/bronze/, enregistre lake.bronze_registry et
  au moins un lake.lineage_event par fichier.
- Rejette explicitement un dataset absent du catalogue.
- Le protocole `LakeSource` est défini et documenté ; l'implémentation batch
  (fichiers) le satisfait ; `subscribe_stream()` est un point d'extension explicite,
  non implémenté.

TESTS :
- Dépôt valide → registre + lignage créés, checksum correct.
- Second dépôt du même fichier (même checksum) → pas de doublon dans le registre
  (idempotence), lignage note l'opération comme ignorée/déjà présente.
- Dataset non catalogué → rejet explicite.
- `pytest` et `ruff check pipeline/lake`.

PROCÉDURE :
1. Proposer un plan court (schéma des tables lake.*, structure data/lake/bronze/).
2. Implémenter dans le périmètre autorisé.
3. Exécuter black, ruff, mypy, pytest.
4. Signaler toute limite (ex. pas de détection de contenu dupliqué sous un autre nom).

LIVRABLE : Résumé, fichiers modifiés, migration Alembic exécutée, commandes et
résultats, limites restantes.

RAPPEL : Bronze ne valide ni ne transforme rien — seule la traçabilité (registre +
lignage) est garantie à cette étape.
```

**Historique de revue (AGENTS.md §4)** : 1ʳᵉ revue → **Rejeté** (périmètre :
contrats T1.2 anticipés, tests mal placés, catalog.py/models.py non énumérés ;
bugs : contrainte unique globale au lieu de `(dataset, checksum)`, lignage par
lot au lieu de par fichier, fichiers orphelins sur échec partiel d'un lot,
écriture de test hors `tmp_path`). Corrections apportées : périmètre clarifié
ci-dessus, tests déplacés vers `pipeline/tests/`, contrats T1.2 retirés,
contrainte composite, commit par fichier (plus d'orphelin possible, statut
`partial` implémenté), `lake_root` injectable dans les tests + tests
supplémentaires couvrant ces cas. 2ᵉ revue → **Validé** (les 5 motifs vérifiés
un par un, par exécution indépendante réelle — commandes et résultats détaillés
dans le verdict du Reviewer). 3 observations mineures non bloquantes relevées
(checksum non reporté sur un échec de copie après calcul, lot vide sans
lineage_event, couverture initiale du cas « fichier après l'échec » — ce
dernier point couvert depuis par un test supplémentaire). **Ticket clos.**

---

## T1.2 — Data Engineer : couche Silver (contrats `pandera`, quarantaine)

```
RÔLE : Data Engineer
CONTEXTE : Lire AGENTS.md, ADR 0002, docs/data-governance.md §2-3 (qualité et
contrats), docs/data-contracts/treasury_cash_flow.md (gabarit à dupliquer pour
treasury_cash_position et treasury_instrument_catalog). Dépend de T1.1 (Bronze livré).

OBJECTIF UNIQUE : Valider et conformer les fichiers Bronze en tables Postgres
`silver.*` typées et dédupliquées, via des schémas `pandera` versionnés, avec
quarantaine motivée des rejets.

PÉRIMÈTRE AUTORISÉ :
- pipeline/lake/contracts/ (schémas pandera : cash_flow_schema.py,
  cash_position_schema.py, instrument_schema.py, + checks.py/readers.py/registry.py,
  briques nécessaires à ces schémas et à silver_conform.py)
- pipeline/lake/silver_models.py (modèles `silver.*` — clarifié après revue,
  même type d'écart d'énumération que catalog.py/models.py pour T1.1)
- pipeline/lake/silver_conform.py
- Migration Alembic ajoutant silver.cash_flow, silver.cash_position,
  silver.instrument, silver.quarantine
- docs/data-contracts/treasury_cash_position.md, docs/data-contracts/treasury_instrument_catalog.md
  (dupliqués depuis le gabarit _template.md)
- pipeline/tests/ (convention tranchée après la revue de T1.1 : pipeline/lake
  n'est pas un concern backend/app)

HORS PÉRIMÈTRE :
- Pas d'agrégation métier (relève de T1.3/gold).
- Pas de correction automatique des rejets : une ligne en quarantaine reste en
  quarantaine jusqu'à intervention explicite (pas de "best effort" silencieux).

CONNAISSANCE MÉTIER À INJECTER (reprend et formalise les règles déjà posées pour
F02 dans le cadrage) :
- `CashFlowSilverSchemaV1` (pandera) : flow_id unique, flow_date de type date,
  direction ∈ {inflow, outflow}, amount ≥ 0 (Decimal), currency == "XAF",
  certainty ∈ {contractual, behavioral}, category non vide.
- `CashPositionSilverSchemaV1` : position_id unique, as_of_date valide,
  available_liquidity ≥ 0, mobilizable_liquidity ≥ 0 et ≤ available_liquidity,
  currency == "XAF".
- `InstrumentSilverSchemaV1` : instrument_id unique, instrument_type ∈ {BTA, OTA},
  tenor_days > 0, rate_pct ≥ 0, fee_bps ≥ 0, day_count_convention renseigné (valeur
  attendue "ACT/360" en phase démo, marquée HYPOTHESE_DEMO si différente).
- Toute ligne en échec de validation → `silver.quarantine` avec
  {dataset, batch_id, row_ref, rule_violated, message}, et un `lake.lineage_event`
  `operation=validate, status=partial` si au moins un rejet, `status=success` sinon.
- Déduplication : sur la clé d'identité de chaque entité (flow_id, position_id,
  instrument_id) — la dernière version (par horodatage bronze) l'emporte.

ACCEPTATION :
- `pipeline.lake.silver_conform.conform_dataset(dataset: str, batch_id) -> SilverConformResult`
  lit le(s) fichier(s) bronze du batch, valide via le schéma pandera correspondant,
  écrit les lignes conformes dans `silver.*`, les rejets dans `silver.quarantine`,
  et au moins un `lake.lineage_event`.
- Les 3 contrats documentaires (`docs/data-contracts/*.md`) existent et sont à jour.

TESTS :
- Pour chaque dataset : un lot 100% valide, un lot avec rejets mélangés (vérifier
  que les lignes valides passent quand même), un lot 100% invalide.
- Idempotence : rejouer le même batch_id ne duplique pas les lignes silver.
- `pytest` et `mypy pipeline/lake`.

PROCÉDURE :
1. Proposer un plan court (un schéma pandera par entité, structure de SilverConformResult).
2. Implémenter, en écrivant les tests de rejet AVANT ou EN MÊME TEMPS.
3. Exécuter black, ruff, mypy, pytest.
4. Mettre à jour les contrats documentaires correspondants.

LIVRABLE : Résumé, fichiers modifiés (y compris les contrats docs/data-contracts/),
migration exécutée, taux de rejet observé sur les cas de test, limites restantes.

RAPPEL : Un rejet est toujours motivé et visible (silver.quarantine) — jamais un
filtrage silencieux.
```

**Implémentation** : `pipeline/lake/contracts/{cash_flow,cash_position,instrument}_schema.py`
(+ `checks.py`, `readers.py`, `registry.py`), `pipeline/lake/silver_models.py`,
`pipeline/lake/silver_conform.py`, migration `migrations/versions/0003_lake_silver.py`,
3 contrats documentaires `docs/data-contracts/`, tests
`pipeline/tests/test_lake_silver.py`. `ruff`/`black`/`mypy` propres. Note
technique : `requirements.txt` mis à jour (`pandera==0.21.0` incompatible avec
l'environnement réel — conflit `multimethod` 2.1 — remplacé par
`pandera==0.36.0` ; `pandas` aligné sur la version réellement testée, `3.0.5`)
— décision technique de l'implémenteur, signalée ici pour visibilité de
l'orchestrateur (bump de dépendance transverse), non remise en cause par le
Reviewer.

**Historique de revue (AGENTS.md §4)** : 1ʳᵉ revue → **Rejeté** — un seul motif
bloquant : `_deduplicate_by_latest_bronze_version` perdait silencieusement une
ligne (aucune quarantaine, aucun lignage) quand deux lignes de même identité
partageaient un horodatage bronze strictement identique (cas non couvert par
les tests initiaux) ; le reste (schémas, lecteurs, upsert inter-lots,
dédoublonnage des quarantaines dataframe-level, migration, contrats
documentaires, qualité statique) vérifié correct dès ce premier passage.
Corrections : le cas d'égalité stricte est désormais explicitement mis en
quarantaine (`duplicate_identity_same_bronze_timestamp`, tie-break documenté :
dernière occurrence du lot retenue), test dédié ajouté (11 tests au total),
périmètre du ticket mis à jour (`silver_models.py` énuméré, emplacement des
tests corrigé en `pipeline/tests/`). 29/29 tests du dépôt complet. Confirmation
du Reviewer : **Validé** — correctif vérifié par reproduction indépendante du
scénario d'origine (nouveau jeu de données, pas le test fourni), absence de
régression sur l'upsert inter-lots, le dédoublonnage des quarantaines
dataframe-level et les conversions `readers.py`. **Ticket clos.**

---

## T1.2b — Data Engineer : correctifs migrations et Silver (audit du 2026-12-27)

**Statut : implémenté, en attente de revue indépendante (AGENTS.md §4).**

Défauts reproduits par un test avant correction :

- Migrations 0001 et 0002 inexécutables sur PostgreSQL (types ENUM créés deux fois).
- Un montant vide désactivait `mobilizable <= available` pour tout le lot.
- Colonne obligatoire absente ou fichier sans ligne : plantage au lieu d'une quarantaine.
- Fichier déjà connu réimporté : `conform_dataset` échouait sur le nouveau lot.
- `is_synthetic = false` et montants infinis acceptés.

Règle retenue : un échec de validation non rattachable à une ligne rejette tout le lot.
`setup.sh` crée désormais les tables par Alembic, et non plus par `init_db`.

Vérification : `SENTINEL_TEST_DATABASE_URL=<base dont le nom finit par _test, vidée par
les tests> pytest`. Sans cette variable, les 3 tests PostgreSQL sont ignorés.

---

## T1.3 — Data Engineer : couche Gold (expose `backend/app/data_hub/`)

```
RÔLE : Data Engineer
CONTEXTE : Lire AGENTS.md, ADR 0002, docs/data-dictionary.md (entités cibles),
data/synthetic/README.md. Dépend de T1.2 (Silver livré). C'est cette tâche qui
fournit la sortie que T2/T3/T4 consomment — eux ne lisent JAMAIS bronze/silver
directement.

OBJECTIF UNIQUE : Publier les tables `gold.*` (strictement alignées sur
docs/data-dictionary.md : CashPosition, CashFlow, Instrument) depuis silver, et
exposer ces entités via `backend/app/data_hub/` (ingestion déjà faite en amont —
ici, lecture structurée + contrôles de cohérence inter-entités + cash-flow ladder).

PÉRIMÈTRE AUTORISÉ :
- pipeline/lake/gold_build.py
- Migration Alembic ajoutant gold.cash_position, gold.cash_flow, gold.instrument
- backend/app/data_hub/ (lecture de gold, calcul du cash-flow ladder F03)
- data/synthetic/ : générateur du jeu synthétique source (seed fixe, documenté dans
  data/synthetic/README.md), si non déjà produit en amont du pipeline bronze
- backend/tests/test_data_hub.py

HORS PÉRIMÈTRE :
- Ne pas toucher aux contrats ScenarioInput/ScenarioResult.
- Ne pas implémenter de calcul financier (relève de T2) ni de projection de
  liquidité (relève de T3) — seulement la position de départ et l'échéancier brut.
- Ne pas inventer de données réelles CCA.

CONNAISSANCE MÉTIER À RESPECTER :
- Entités cibles (docs/data-dictionary.md), inchangées par ce travail : CashPosition
  {position_id, as_of_date, currency="XAF", available_liquidity,
  mobilizable_liquidity, source_dataset, is_synthetic}, CashFlow {flow_id,
  flow_date, direction, amount, currency, category, certainty, source_dataset},
  Instrument {instrument_id, instrument_type, issuer_country, nominal_unit,
  tenor_days, rate_pct, price_pct, issue_date, maturity_date,
  day_count_convention, fee_bps, is_synthetic}.
- Jeu minimal pour la démo (à produire si T1.1 n'a pas déjà reçu ce jeu) :
  1 CashPosition (available_liquidity ~10 Md FCFA, cf. maquette §5, illustratif),
  ~30-60 CashFlow sur 30 jours (besoins cumulés nets ~6,5 Md FCFA à J+30, même
  ordre de grandeur que la maquette, sans lien réel CCA), ≥2 BTA (13 et 52
  semaines) + 1 OTA (2 ans) dans le catalogue Instrument.
- Position de liquidité (F03) : fonction pure calculant les totaux (entrées,
  sorties, solde net) et un échéancier (cash-flow ladder) par date, à partir des
  tables gold.cash_position + gold.cash_flow.
- Contrôle de cohérence inter-entités propre à gold (au-delà de silver) : somme des
  CashFlow cohérente avec l'horizon de la CashPosition associée ; aucun
  Instrument dupliqué par instrument_id.

ACCEPTATION :
- `pipeline.lake.gold_build.publish_gold(batch_id) -> GoldPublishResult` reconstruit
  gold.* depuis silver.* et écrit un `lake.lineage_event` (`operation=publish,
  layer=gold`).
- backend/app/data_hub/ expose : `load_cash_position(as_of_date)`,
  `load_cash_flows(as_of_date, horizon_days)`, `load_instrument_catalog()`,
  `compute_cash_position_ladder(...) -> ladder`.
- Toute donnée exposée porte is_synthetic = true.

TESTS :
- Reconstruction gold depuis un silver de test → cohérence des totaux.
- Cohérence du cash-flow ladder (somme des flux = variation de liquidité projetée).
- Traçabilité : depuis une ligne gold, retrouver son `lineage_event` silver puis
  bronze (test d'intégration de bout en bout du lignage).
- `pytest backend/tests/test_data_hub.py` et `ruff check backend/app/data_hub pipeline/lake`.

PROCÉDURE :
1. Proposer un plan court (mapping silver → gold, signature des fonctions exposées).
2. Implémenter dans le périmètre autorisé.
3. Exécuter black, ruff, mypy, pytest.
4. Signaler explicitement les hypothèses provisoires (montants illustratifs du jeu
   synthétique, convention ACT/360 des instruments).

LIVRABLE : Résumé des changements, fichiers modifiés, commandes exécutées et
résultats, démonstration de la remontée de lignage gold→silver→bronze, risques/
limites restants.

RAPPEL : Ne pas inventer de règle financière ni modifier un contrat sans accord
explicite de l'orchestrateur humain ; gold est reconstruit depuis silver, jamais
une source de vérité parallèle.
```

---

**Implémentation T1.3 (2026-12-28) — en attente de revue indépendante (AGENTS.md §4).**
`scripts/generate_synthetic_data.py`, `pipeline/lake/{gold_models,gold_build,run_batch}.py`,
migration 0004, `backend/app/data_hub/`, `backend/tests/test_data_hub.py`. Choix à relire :

- Une position et ses flux sont reliés par `source_dataset`. Sans ce lien, deux arrêtés
  aux horizons chevauchants seraient additionnés.
- Gold est remplacé en une transaction ; une incohérence laisse la version précédente.
- `run_batch` ne publie rien si silver contient un rejet : un décaissement manquant
  surestimerait la liquidité.
- Les fonctions `load_*` reçoivent la session en premier argument.
- La position est supposée d'ouverture : un flux du jour d'arrêté compte dans J0
  (HYPOTHESE_DEMO, À_VALIDER_METIER).

Limite connue : silver ajoute et met à jour, mais ne supprime pas. Un flux retiré d'un
fichier réémis pour le même arrêté resterait donc publié ; à traiter au lot J11-J17.

---

## T2 — Quant/Treasury : Treasury Investment Engine BTA/OTA (F05/F06)

```
RÔLE : Quant/Treasury
CONTEXTE : Lire AGENTS.md (règle 1 : aucune invention non taguée), docs/glossary.md,
docs/data-dictionary.md (entité Instrument), docs/api-contracts.md
(ProposedInvestmentItem, InvestmentMetrics).

OBJECTIF UNIQUE : Implémenter dans backend/app/investment/ les calculs déterministes
de rendement d'un placement BTA/OTA simulé, isolés, purs et testés indépendamment.

PÉRIMÈTRE AUTORISÉ :
- backend/app/investment/
- backend/tests/financial/test_investment_engine.py

HORS PÉRIMÈTRE :
- Pas de pricing obligataire complet (valeur actuelle des coupons, duration,
  sensibilité) : explicitement différé au lot MVP J18-J25 (« Investment Engine
  revu », cf. §6 du cadrage et liste de lecture « avant pilote »). Pour la démo,
  BTA et OTA utilisent la MÊME convention simplifiée décrite ci-dessous.
- Ne pas toucher aux contrats Pydantic (backend/app/api/schemas.py).
- Ne pas décider des contraintes de liquidité (relève de T4/decision).

CONNAISSANCE MÉTIER À INJECTER (toutes les formules ci-dessous sont des
HYPOTHESE_DEMO — conventions de marché monétaire usuelles pour un titre à taux fixe,
À VALIDER avec un spécialiste trésorerie/marché avant tout usage réel) :

1. **Convention de décompte** : Actual/360 (jours exacts / base 360), convention
   courante pour les instruments de marché monétaire à court terme. `tenor_days` tel
   que fourni par ProposedInvestmentItem (ou Instrument.tenor_days du catalogue
   gold.instrument publié par T1.3).

2. **Intérêt simple sur la durée du placement** (identique pour BTA et OTA en phase
   démo — un vrai calcul obligataire actuariel pour l'OTA est hors périmètre démo) :

   ```
   gross_interest = amount * (rate_pct / 100) * (tenor_days / 360)
   gross_proceeds_at_maturity = amount + gross_interest
   gross_yield_pct_annualized = rate_pct   # déjà annualisé par construction
   ```

3. **Frais** (`fee_bps`, en points de base, prélevés sur le montant investi à
   l'entrée — hypothèse démo) :

   ```
   fee_amount = amount * (fee_bps / 10_000)
   net_proceeds_at_maturity = gross_proceeds_at_maturity - fee_amount
   net_interest = net_proceeds_at_maturity - amount
   net_yield_pct_annualized = (net_interest / amount) * (360 / tenor_days) * 100
   ```

4. **Agrégation multi-placements** (`InvestmentMetrics`, pondération par montant) :

   ```
   total_invested = Σ amount_i
   weighted_gross_yield_pct = Σ(amount_i * gross_yield_pct_i) / total_invested
   weighted_net_yield_pct   = Σ(amount_i * net_yield_pct_i)   / total_invested
   total_fees = Σ fee_amount_i
   ```

5. **Cas limites obligatoires** (voir §10 du cadrage) : `rate_pct = 0`,
   `fee_bps = 0`, `tenor_days` très court (1 jour) et très long (3650 jours),
   plusieurs placements de montants très différents (vérifier que la pondération
   n'est pas une simple moyenne arithmétique), `amount` ou `tenor_days` invalides
   (déjà rejetés par le contrat Pydantic — ne pas dupliquer cette validation ici,
   seulement les cas métier à la marge du contrat).

ACCEPTATION :
- Fonction pure `price_investment(item: ProposedInvestmentItem) -> InvestmentLegResult`
  et fonction d'agrégation `aggregate_investments(items) -> InvestmentMetrics`
  exposées par backend/app/investment/.
- Toute hypothèse de convention reprise dans le code est commentée `# HYPOTHESE_DEMO`
  et listée dans les `assumptions` du futur ScenarioResult (relié par T4).
- Résultats cohérents avec un calcul manuel sur au moins 2 cas (tableur de référence
  à joindre dans le livrable, pas nécessairement versionné).

TESTS :
- Cas limites de la section « connaissance métier » ci-dessus, un par un.
- Test de non-régression : taux identique sur BTA 52 semaines et OTA 2 ans donne le
  même rendement net annualisé (confirme l'absence de différenciation BTA/OTA en
  phase démo — documenté comme limite connue).
- `pytest backend/tests/financial/` et `mypy backend/app/investment`.

PROCÉDURE :
1. Proposer un plan court (signatures de fonctions, structure de résultat intermédiaire).
2. Implémenter strictement les formules ci-dessus, chacune commentée `HYPOTHESE_DEMO`.
3. Écrire les tests de cas limites AVANT ou EN MÊME TEMPS que l'implémentation.
4. Exécuter black, ruff, mypy, pytest.
5. Signaler explicitement que le pricing obligataire complet OTA (duration,
   sensibilité, valeur actuelle des coupons) reste à faire en MVP J18-J25.

LIVRABLE : Résumé, fichiers modifiés, commandes exécutées, tableau de vérification
manuelle des cas limites, rappel explicite des limites (BTA=OTA en démo, ACT/360 non
confirmé).

RAPPEL : Ne pas inventer de règle financière non taguée ; toute convention
introduite ici est provisoire et doit apparaître dans `assumptions`.
```

---

**Implémentation T2 (2026-12-28) — en attente de revue indépendante (AGENTS.md §4).**
`backend/app/investment/engine.py`, `backend/tests/financial/test_investment_engine.py`.

- `aggregate_investments` reçoit la liquidité résiduelle en paramètre : le contrat
  `InvestmentMetrics` l'exige, mais elle vient du moteur de liquidité.
- Le test de non-régression « BTA 52 semaines = OTA 2 ans à taux égal » n'est vrai que
  sans frais. À frais égaux, le titre long a un rendement net annualisé supérieur, car
  les frais sont étalés sur une durée plus longue. Les deux cas sont testés.
- Montants arrondis au centime (demi supérieur), taux agrégés à 4 décimales.

**Formules 1 à 3 remplacées par T2b.** Vérification manuelle des anciennes formules :

| Placement | Taux | Durée | Frais | Intérêt net | Rendement net |
|---|---|---|---|---|---|
| 2 Md | 5,5 % | 91 j | 5 pb | 26 805 555,56 | 5,3022 % |
| 2 Md | 6,5 % | 364 j | 5 pb | 130 444 444,44 | 6,4505 % |
| 2 Md | 7,5 % | 731 j | 10 pb | 302 583 333,33 | 7,4508 % |

---

## T3 — Quant/Treasury : Liquidity Intelligence Engine, projection déterministe (F03 suite)

```
RÔLE : Quant/Treasury
CONTEXTE : Lire AGENTS.md, docs/data-dictionary.md (CashPosition, CashFlow),
docs/api-contracts.md (HorizonLiquidityPoint). Dépend du cash-flow ladder produit
par T1.3 (backend/app/data_hub, lui-même alimenté par la couche gold).

OBJECTIF UNIQUE : Implémenter dans backend/app/liquidity/ la projection déterministe
de la liquidité par horizon (J0 à J+forecast_horizon_days), avec et sans placement,
et les besoins cumulés — PAS de modèle statistique/ML (relève du lot MVP F04,
J26-J32).

PÉRIMÈTRE AUTORISÉ :
- backend/app/liquidity/
- backend/tests/financial/test_liquidity_engine.py

HORS PÉRIMÈTRE :
- Pas de prévision J+1/J+7/J+30 par modèle statistique (F04, baseline/backtest MAE-
  WAPE) : explicitement un lot MVP ultérieur, distinct de cette projection
  déterministe de démo.
- Pas de bornes d'incertitude (lower_bound/upper_bound) : le contrat
  HorizonLiquidityPoint actuel (backend/app/api/schemas.py) n'en porte pas en phase
  démo — ne pas les ajouter sans ADR.
- Ne pas décider des contraintes (relève de T4/decision).

CONNAISSANCE MÉTIER À INJECTER :

1. **Projection de référence (baseline, sans placement)**, pour chaque jour
   `h` de 0 à `forecast_horizon_days` :

   ```
   baseline_liquidity[h] = available_liquidity
       + Σ(amount des inflows avec flow_date <= as_of_date + h jours)
       - Σ(amount des outflows avec flow_date <= as_of_date + h jours)
   ```

   (cumul strictement croissant en nombre de flux inclus — pas de ré-estimation,
   flux purement contractuels/comportementaux tels que fournis par le Data Hub.)

2. **Besoins cumulés** (`cumulative_needs[h]`) :

   ```
   cumulative_needs[h] = Σ(amount des outflows avec flow_date <= as_of_date + h jours)
   ```

3. **Liquidité post-placement** (`post_investment_liquidity[h]`) — l'argent investi
   quitte la liquidité disponible immédiatement (J0) et n'y revient qu'à l'échéance
   du placement si celle-ci tombe dans l'horizon :

   ```
   post_investment_liquidity[h] = baseline_liquidity[h]
       - Σ(amount_i des placements proposés, pour tout i)   # immobilisé dès J0
       + Σ(net_proceeds_at_maturity_i si tenor_days_i <= h)  # réintégré à l'échéance
   ```

   (`net_proceeds_at_maturity_i` vient du moteur T2 — Liquidity importe le résultat
   de Investment, jamais l'inverse, pour garder les moteurs isolés et testables.)

4. **Cas limites obligatoires** : `forecast_horizon_days = 1` (projection minimale),
   aucun flux (`expected_flows = []`), aucun placement proposé (le scénario
   « Sans placement » de la maquette §5 doit redonner
   `post_investment_liquidity == baseline_liquidity` sur tout l'horizon), placement
   dont l'échéance dépasse l'horizon de projection (ne doit jamais être réintégré
   dans la fenêtre), plusieurs placements avec échéances différentes dans le même
   scénario.

ACCEPTATION :
- Fonction pure `project_liquidity(position, flows, proposed_investments,
  horizon_days) -> list[HorizonLiquidityPoint]` conforme au contrat existant.
- Le scénario « Sans placement » reproduit exactement `baseline_liquidity` dans
  `post_investment_liquidity`.
- Cohérence avec le jeu synthétique : 10 Md FCFA disponibles et 6,5 Md de besoins nets
  donnent 3,5 Md à J+30 sans placement, et -0,5 Md avec un placement de 4 Md échéant
  après l'horizon. (Les « 6 Md » de la maquette §5 du cadrage ignorent les flux : c'est
  le disponible moins le placement, pas une projection.)

TESTS :
- Chaque cas limite listé ci-dessus.
- Test d'intégration avec le jeu synthétique publié en gold par T1.3 (une fois
  disponible) : cohérence bout-en-bout position → ladder → projection.
- `pytest backend/tests/financial/test_liquidity_engine.py` et
  `mypy backend/app/liquidity`.

PROCÉDURE :
1. Proposer un plan court (dépendance explicite sur le résultat de T2 pour la
   réintégration à l'échéance — coordination avec l'orchestrateur si T2 n'est pas
   encore livré : utiliser un stub `net_proceeds_at_maturity = amount` en attendant,
   marqué `# TODO(T2)`).
2. Implémenter, tester, vérifier les cas limites.
3. Exécuter black, ruff, mypy, pytest.
4. Signaler explicitement qu'aucune incertitude n'est modélisée en phase démo.

LIVRABLE : Résumé, fichiers modifiés, commandes exécutées, confirmation du cas
« Sans placement », risques/limites (absence de modèle d'incertitude, dépendance au
TODO(T2) si applicable).

RAPPEL : Ne pas inventer de règle financière non taguée ; ne pas modifier le contrat
HorizonLiquidityPoint.
```

---

**Implémentation T3 (2026-12-28) — en attente de revue indépendante (AGENTS.md §4).**
`backend/app/liquidity/projection.py`, `backend/tests/financial/test_liquidity_engine.py`.
Les quatre scénarios attendus par T4 (0, 2, 3 et 4 Md) sont vérifiés sur le jeu gold.

- Un flux antérieur à l'arrêté est refusé : il est déjà compris dans la position.
- Frais comptés à l'échéance seulement et montant mobilisable non contrôlé : corrigé par T2b.

---

## T2b — Quant/Treasury : conventions BTA/OTA, résistance, montant mobilisable

**Statut : implémenté le 2026-12-28 avec l'accord du porteur, en attente de revue
indépendante (AGENTS.md §4).** Fichiers : `backend/app/investment/engine.py`,
`backend/app/liquidity/projection.py` et `stress.py`, `backend/app/decision/constraints.py`.

Conventions (documents BEAC pour le Cameroun, 2020 ; `A_VALIDER_METIER` pour les règles
en vigueur et les autres pays) :

- **BTA** : intérêts précomptés sur le nominal, ACT/360. `amount` est le montant décaissé,
  donc `nominal = amount / (1 - taux × jours / 360)`, remboursé à l'échéance.
- **OTA** : acheté au pair, coupon annuel, année civile de 365 ou 366 jours, principal
  remboursé à la fin. Les coupons tombant dans l'horizon entrent dans la projection.
- **Frais** : payés à J0, en plus de `amount`.
- **Rendement** : taux actuariel annuel, base 365, pour comparer BTA et OTA.

Vérification pour 2 Md placés le 4 janvier 2027 :

| Titre | Taux | Frais | Intérêt net | Rendement net |
|---|---|---|---|---|
| BTA 13 semaines | 5,5 % | 5 pb | 27 197 580,25 | 5,564 % |
| BTA 52 semaines | 6,5 % | 5 pb | 139 690 967,47 | 7,001 % |
| OTA 2 ans | 7,5 % | 10 pb | 298 000 000,00 | 7,434 % |

- **Résistance** : `stress_customer_inflows` réduit de 5, 10 et 20 % les seuls
  encaissements estimés (`behavioral`), puis donne la baisse maximale supportée avant le
  seuil. Pour 2 Md en BTA 13 semaines : 4,8 %. Les chocs sont une `HYPOTHESE_DEMO`.
- **Montant mobilisable** : `check_mobilizable_liquidity` signale un placement, frais
  compris, supérieur à la liquidité mobilisable. T4 doit l'appeler pour bloquer.
- Non couverts : prix différent du pair, coupon couru, revente avant l'échéance, jours
  fériés, coût de financement, fiscalité.

---

## T4 — Backend : orchestration `/scenarios/simulate` + Decision & Risk Cockpit (F07/F08/F09)

```
RÔLE : Backend
CONTEXTE : Lire AGENTS.md, docs/api-contracts.md (endpoint
POST /api/v1/scenarios/simulate), docs/data-dictionary.md (Constraint, DecisionBrief).
Dépend de T1.3 (data_hub/gold), T2 (investment), T3 (liquidity) livrés et testés.

OBJECTIF UNIQUE : Implémenter backend/app/decision/ (comparaison de scénarios,
contrôle de contraintes, génération de DecisionBrief) et brancher l'endpoint
POST /api/v1/scenarios/simulate qui orchestre data_hub → investment → liquidity →
decision et retourne un ScenarioResult conforme au contrat existant.

PÉRIMÈTRE AUTORISÉ :
- backend/app/decision/
- backend/app/api/router.py (ajout de l'endpoint simulate, pas de modification des
  endpoints existants /health et /contracts/meta)
- backend/tests/test_scenarios_simulate.py

HORS PÉRIMÈTRE :
- Pas de persistance en base (PostgreSQL/SQLAlchemy) pour le DecisionBrief en phase
  démo : calcul et retour à la demande (in-memory), la persistance/workflow complet
  de validation (status draft/submitted/approved/rejected avec validator_id) est un
  lot MVP (J33-J38, F10/F11 audit/RBAC avancé).
- Ne pas inventer de ratio prudentiel COBAC réel : la seule contrainte de démo est
  celle décrite ci-dessous, explicitement fictive.
- Ne pas modifier ScenarioInput/ScenarioResult sans ADR.

CONNAISSANCE MÉTIER À INJECTER :

1. **Contrainte de démonstration** (Constraint, HYPOTHESE_DEMO — PAS un ratio COBAC
   réel ; règle remplacée le 2026-12-28 avec l'accord du porteur du projet, seuil
   À_VALIDER_METIER) :

   ```
   code   = "MIN_LIQUIDITY_FLOOR"
   mesure = min(post_investment_liquidity[h]) pour h de 0 à forecast_horizon_days
   seuil  = paramètre associé à constraints_version (démo : 500 000 000 FCFA, fictif)
   severity:
     - mesure < seuil            → "breach"
     - seuil <= mesure < 1,2 × seuil → "warning" (marge de 20 %, HYPOTHESE_DEMO)
     - sinon                     → pas d'entrée dans constraint_breaches
   message : premier jour sous le seuil, puis jour et montant du point bas
   ```

   Pourquoi : post_investment_liquidity est déjà nette des décaissements. L'ancienne
   règle la comparait à cumulative_needs, donc comptait les besoins deux fois et
   signalait une alerte même sans placement. Elle ne regardait en outre que le dernier
   jour, alors qu'une tension peut survenir avant.

   Résultats attendus sur le jeu synthétique (placement au-delà de 30 jours, hors
   frais) :

   | Placement | Point bas (J+25) | J+30 | Alerte |
   |---|---|---|---|
   | 0 | 2,9 Md | 3,5 Md | aucune |
   | 2 Md | 0,9 Md | 1,5 Md | aucune |
   | 3 Md | -0,1 Md | 0,5 Md | breach |
   | 4 Md | -1,1 Md | -0,5 Md | breach |

   Ajouts de T2b : appeler `check_mobilizable_liquidity` (breach
   `MAX_MOBILIZABLE_LIQUIDITY`, placement bloqué) et `stress_customer_inflows`, dont le
   résultat est présenté à côté du verdict (dans le DecisionBrief : le contrat
   ScenarioResult reste inchangé).

2. **Comparaison de scénarios (F07)** : le scénario courant est TOUJOURS comparé
   au scénario « Sans placement » (proposed_investments = []) sur la même position
   et les mêmes flux — c'est la référence de la maquette §5 du cadrage. Exposer
   cette comparaison dans les `assumptions` (texte explicite, ex. « Comparé au
   scénario sans placement : liquidité résiduelle à J+30 de X Md FCFA contre Y Md
   FCFA »).

3. **DecisionBrief (F09)** — structure alignée sur docs/data-dictionary.md :
   `brief_id` (généré, ex. `f"DB-{scenario_id}"`), `scenario_id`, `as_of_date`,
   `assumptions` (liste, agrège celles d'investment + liquidity + decision),
   `data_sources` (ex. `["data/synthetic/..."]` avec mention is_synthetic),
   `compared_options` (scénario proposé vs « Sans placement »),
   `impacts` (delta de liquidité résiduelle, rendement net total),
   `constraint_breaches`, `limits` (texte, ex. « Conventions BTA/OTA
   (BEAC 2020) non validées par un spécialiste »), `status = "draft"` par défaut
   en phase démo (pas de workflow de validation persisté).

ACCEPTATION :
- `POST /api/v1/scenarios/simulate` (rôle minimal `analyst`, cf. RBAC existant)
  prend un `ScenarioInput`, retourne un `ScenarioResult` strictement conforme au
  schéma Pydantic existant (aucun champ ajouté sans ADR).
- Le DecisionBrief est généré en mémoire et retourné par un second endpoint
  `GET /api/v1/decisions/{scenario_id}/brief` (à documenter dans
  docs/api-contracts.md — mise à jour autorisée, additive uniquement).
- Les `assumptions` de ScenarioResult contiennent explicitement les tags
  `HYPOTHESE_DEMO` hérités de T2/T3 et la mention de la comparaison « Sans
  placement ».

TESTS :
- Intégration bout-en-bout : ScenarioInput réaliste (issu du jeu T1) → ScenarioResult
  cohérent, breach déclenché volontairement (placement trop important) et non
  déclenché (placement raisonnable).
- RBAC : accès refusé sans rôle, refusé pour `assistant_ro`, autorisé pour `analyst`
  et `validator`.
- `pytest backend/tests/test_scenarios_simulate.py`, `mypy backend/app`.

PROCÉDURE :
1. Proposer un plan court (signatures, orchestration des 3 moteurs, gestion
   d'erreurs si T1/T2/T3 lèvent une exception métier).
2. Implémenter dans le périmètre autorisé uniquement.
3. Exécuter black, ruff, mypy, pytest sur l'ensemble backend/.
4. Mettre à jour docs/api-contracts.md (section additive, endpoint simulate +
   brief) et signaler toute hypothèse.

LIVRABLE : Résumé, fichiers modifiés (y compris docs/api-contracts.md), commandes
exécutées, confirmation RBAC, limites explicites (pas de persistance, contrainte
fictive).

RAPPEL : Ne pas inventer de règle financière ni modifier un contrat existant sans
accord explicite ; toute extension de contrat est additive et documentée.
```

---

**Implémentation T4 (2026-12-28) — en attente de revue indépendante (AGENTS.md §4).**
`backend/app/decision/` (`constraints`, `service`, `brief`, `wording`), `backend/app/api/router.py`,
`backend/tests/test_scenarios_simulate.py`. `ScenarioInput` et `ScenarioResult` sont inchangés.

- Hors du périmètre prévu, car nécessaires : `backend/app/core/database.py` (session
  PostgreSQL), `backend/app/main.py` (mémoire des fiches), `backend/app/liquidity/stress.py`
  (cumul en un seul passage, résultats identiques), `pipeline/tests/conftest.py` (SQLite
  partagé avec l'API).
- `available_liquidity` et les flux viennent du scénario, le mobilisable vient de gold. Les
  écarts de saisie sont signalés (`SAISIE`), pas refusés.
- Frais de 5 pb compris, points bas à J+25 pour 2, 3 et 4 Md : 899 M, -102 M et -1,1 Md FCFA.
- Un seuil franchi laisse la fiche disponible, un montant supérieur au mobilisable la bloque.
- Les fiches restent en mémoire d'un seul processus : ne pas lancer plusieurs workers.
- Le rôle vient d'un en-tête déclaré par l'appelant : ce n'est pas une authentification.
  Validation, rejet et piste d'audit relèvent du lot J33-J38.

---

## T5 — Frontend : Decision & Risk Cockpit (démo bout-en-bout)

```
RÔLE : Frontend
CONTEXTE : Lire AGENTS.md, docs/functional-spec.md (parcours principal §3),
docs/api-contracts.md. Dépend de T4 (endpoint /scenarios/simulate disponible,
au moins en version mockée si T4 n'est pas terminé).

OBJECTIF UNIQUE : Construire l'écran Cockpit reproduisant le flux de démonstration
(sélection scénario → appel API → courbe de liquidité → comparaison des scénarios →
fiche de décision), fidèle à la maquette §5 du cadrage (bandeau « données
synthétiques », tuiles KPI, courbe J à J+30, histogramme comparatif).

PÉRIMÈTRE AUTORISÉ :
- frontend/src/pages/, frontend/src/components/, frontend/src/features/,
  frontend/src/services/
- frontend/src/App.tsx (intégration du routage vers le Cockpit)

HORS PÉRIMÈTRE :
- Pas d'authentification complète (le header X-Sentinel-Role peut être simulé par
  un sélecteur de rôle de démo, clairement étiqueté comme tel).
- Pas de persistance ni de workflow de validation multi-utilisateur réel.
- Ne pas modifier les types générés depuis schemas/ sans qu'un ADR les ait changés
  côté backend.

CONNAISSANCE MÉTIER / UX À RESPECTER (maquette §5 du cadrage) :
- Bandeau permanent « Démonstrateur — données synthétiques uniquement » (déjà
  présent dans App.tsx, à conserver et étendre à tout écran du Cockpit).
- **À TRANCHER avant T5** : `cumulative_needs` cumule tous les décaissements bruts, soit
  18,9 Md à J+30 sur le jeu synthétique. La tuile « Marge théorique » définie ci-dessous
  afficherait donc -8,9 Md alors que la liquidité reste positive. Proposition : « Besoins
  nets » (liquidité initiale moins `baseline_liquidity` à l'horizon, 6,5 Md) et « Point
  bas » (minimum de la courbe, 2,9 Md), sans changer le contrat.
- 4 tuiles KPI : Liquidité disponible, Besoins à l'horizon choisi, Marge théorique
  (liquidité - besoins, AVANT placement), Rendement cible (weighted_net_yield_pct
  du scénario courant).
- Graphique 1 : courbe de liquidité projetée J à J+horizon (baseline_liquidity),
  ligne pointillée des besoins cumulés (cumulative_needs) — Recharts, axe X en
  jours, axe Y en Md FCFA.
- Graphique 2 : histogramme comparant la liquidité résiduelle en fin d'horizon pour
  plusieurs montants de placement (ex. 0, 2, 3, 4 Md FCFA) — permet de rejouer
  plusieurs appels à /scenarios/simulate avec des proposed_investments différents
  et de superposer les résultats, exactement comme la maquette.
- Chaque chiffre affiché doit porter une mention explicite de son statut
  (`is_synthetic`, `HYPOTHESE_DEMO` le cas échéant) — jamais de chiffre « nu »
  présenté comme une donnée réelle CCA.
- Formulaire de scénario (F05) : montant, instrument (BTA/OTA), taux, échéance en
  jours — validé côté client avant envoi (montant > 0, taux >= 0, échéance > 0).

ACCEPTATION :
- Un utilisateur peut : choisir un horizon, saisir un scénario de placement,
  déclencher le calcul, voir la courbe de liquidité et le comparatif, consulter la
  fiche de décision (assumptions, impacts, limites) retournée par T4.
- Aucune valeur masquée ou approximée sans l'étiquette appropriée.
- `npm run lint`, `npm test`, `npm run build` passent dans `frontend/`.

TESTS :
- Tests de composants (Testing Library) sur le rendu des tuiles KPI et du
  formulaire de scénario (validation des champs).
- Test d'intégration légère avec l'API mockée (MSW ou fixture) reproduisant un
  ScenarioResult de référence.

PROCÉDURE :
1. Proposer un plan court (découpage des composants, state management minimal —
   @tanstack/react-query déjà en dépendance).
2. Implémenter dans le périmètre autorisé.
3. Exécuter lint, tests, build.
4. Signaler toute limite UX (ex. pas de responsive mobile avancé en phase démo).

LIVRABLE : Résumé, fichiers modifiés, commandes exécutées, capture ou description
du parcours testé manuellement contre le backend de T4.

RAPPEL : Ne jamais présenter une donnée synthétique sans l'étiqueter comme telle.
```

---

**Implémentation T5 (2026-12-28) — en attente de revue indépendante (AGENTS.md §4).**
Trois pages reliées à l'API : vue d'ensemble, placements, fiche de décision. Entrée par choix
d'un profil de démonstration, sans mot de passe. Aucun calcul financier dans le navigateur.

- **Arbitrages** : la tuile « Marge théorique » est remplacée par « besoins nets » et « point
  bas », comme proposé ci-dessus. L'histogramme est remplacé par quatre cartes (0, 2, 3 et 4 Md)
  avec courbe, point bas et verdict. Les boutons 7, 14 et 30 jours changent l'affichage, pas
  l'horizon du verdict : un horizon court cacherait le creux du 29 janvier.
- **Hors du périmètre prévu, car nécessaires** : `GET /api/v1/treasury/situation`, les fichiers
  de configuration du frontend, et `scripts/demo.py` (démonstration sur un poste, avec SQLite).
- `tsc -b` écrivait des fichiers `.js` dans `src/`, que Vite lisait à la place des sources :
  corrigé par `noEmit`.
- Le verdict n'est affiché que s'il correspond au montant et aux conditions à l'écran.
- Vérifié dans Chrome contre l'API : parcours complet, clair et sombre, impression de la fiche.
  Sans défilement à partir d'une fenêtre d'environ 1200 × 690.
- **Limites** : sur petit écran, les pages défilent. Les fiches de la liste sont celles de
  l'onglet. Calendrier, flux, données, journal et validation restent à faire. L'image Docker
  du frontend n'a pas été reconstruite.

---

## T6 — QA/Security : cas de référence financiers et gating CI (transverse)

```
RÔLE : QA/Security
CONTEXTE : Lire AGENTS.md §10 (QA, validation et sécurité du cadrage), la checklist
de docs/agent-workflow/task-prompt-template.md §2. Peut démarrer dès que T1.1/T2/T3
livrent leurs premières fonctions pures (ne pas attendre T4/T5 pour commencer).

OBJECTIF UNIQUE : Consolider une suite de cas de référence financiers indépendants
(non écrits par T2/T3 elles-mêmes) pour les moteurs investment/liquidity, vérifier
le RBAC refusé par défaut sur tous les nouveaux endpoints, et s'assurer que la CI
(`.github/workflows/ci.yml`) couvre l'ensemble du nouveau code.

PÉRIMÈTRE AUTORISÉ :
- backend/tests/financial/ (cas de référence additionnels, indépendants de ceux de
  T2/T3)
- backend/tests/test_rbac_*.py
- .github/workflows/ci.yml (ajouts de jobs/étapes uniquement, pas de suppression de
  contrôle existant)

HORS PÉRIMÈTRE :
- Ne pas corriger les bugs trouvés soi-même dans data_hub/investment/liquidity/
  decision : les signaler à l'orchestrateur pour renvoi au bon agent (séparation
  rédacteur/vérificateur).
- Ne pas relâcher une contrainte RBAC pour faire passer un test.

CONNAISSANCE MÉTIER À VÉRIFIER (cas de référence minimaux, cf. §10 du cadrage) :
- Taux nul (`rate_pct = 0`) → rendement net = -frais exactement.
- Prix au pair (si un prix est manipulé ailleurs que taux/montant) → à vérifier une
  fois T2 livré si un champ price_pct est utilisé.
- Dates limites : `tenor_days = 1`, `forecast_horizon_days = 1`, placement dont
  l'échéance tombe exactement le dernier jour de l'horizon (doit être réintégré),
  un jour après (ne doit pas l'être).
- Flux multiples le même jour (somme correcte, pas d'écrasement).
- Arrondis : vérifier l'absence de dérive de centime sur une agrégation de
  plusieurs placements (utiliser Decimal partout, jamais float).
- RBAC : chaque nouvel endpoint testé pour les 5 rôles (`admin`, `analyst`,
  `validator`, `auditor`, `assistant_ro`) + absence de rôle (401) + rôle invalide
  (403).

ACCEPTATION :
- Tous les cas listés ci-dessus sont couverts par un test, indépendamment de ceux
  déjà écrits par T2/T3 (peut dupliquer intentionnellement pour vérification
  croisée).
- La CI exécute : `black --check`, `ruff check`, `mypy`, `pytest` (backend complet)
  et `npm run lint && npm test && npm run build` (frontend) sur chaque PR.
- Rapport de couverture des modules financiers (`pytest --cov=backend/app/investment
  --cov=backend/app/liquidity`) ≥ 90 %.

TESTS :
- (Cette tâche EST la production de tests — voir ACCEPTATION.)

PROCÉDURE :
1. Proposer un plan court listant les cas de référence prévus avant écriture.
2. Écrire les tests, les exécuter, consigner tout écart avec le comportement de
   T2/T3/T4 (sans corriger soi-même).
3. Vérifier/compléter la CI.
4. Signaler à l'orchestrateur tout bug trouvé, avec le cas reproductible.

LIVRABLE : Résumé, liste des bugs trouvés et renvoyés (avec cas reproductible),
rapport de couverture, confirmation RBAC exhaustive.

RAPPEL : Vérifier, ne pas corriger les modules métier d'un autre agent ; signaler à
l'orchestrateur.
```

---

## T8 — Vision groupe : plusieurs banques et menu complet

**Statut : implémenté le 2026-12-30 à la demande du porteur, en attente de revue indépendante
(AGENTS.md §4).** Décisions et limites : `docs/adr/0004-vision-groupe-multi-entites.md`.

- **Données** : jeu `treasury_entity`, `entity_id` dans les positions, migration 0005. Les
  chiffres de la Banque A sont identiques au jeu précédent.
- **API** : `/treasury/group` et `/treasury/flows`, `entity_id` pour les autres points.
- **Cockpit** : vue groupe (accueil), banques, projection, entrées et sorties, échéances,
  placements, fiches, résistance, données. Les banques à surveiller restent dans le menu.
- **Vérifié** : tests Python (PostgreSQL compris), tests des écrans, parcours dans Chrome en
  1200, 1366, 1500 et 1920 pixels de large, clair et sombre. Sur téléphone, les pages défilent.
- **Lots suivants proposés** : coût de refinancement, réserves obligatoires, portefeuille de
  titres ; puis limites, change et veille BEAC/COBAC.

---

## T9 — Marché réel, contreparties et créances

**Statut : implémenté le 2026-12-30 à la demande du porteur, en attente de revue indépendante
(AGENTS.md §4).** Décisions et limites : `docs/adr/0005-marche-reel-et-risques-fictifs.md`.

- **Données réelles** : courbes, taux BEAC, adjudications, marché secondaire, avec leur source.
- **Données fictives** : 12 contreparties, 34 engagements, migration 0006.
- **API** : `/market/overview` et `/risk/exposures`.
- **Cockpit** : cinq pages (courbe des taux, adjudications, marché secondaire, contreparties,
  créances). L'en-tête dit si la page est réelle ou fictive.
- **Vérifié** : tests Python (PostgreSQL compris), tests des écrans, parcours dans Chrome en
  1200, 1366, 1500 et 1920 pixels de large, clair et sombre.
- **Lots suivants proposés** : coût de refinancement par banque, réserves obligatoires,
  portefeuille de titres ; collecte automatique de la BEAC, si les sites l'autorisent.

---

## T10 — Normes COBAC et BEAC

**Statut : implémenté le 2026-12-30 à la demande du porteur, en attente de revue indépendante
(AGENTS.md §4).** Règles, sources et limites : `docs/adr/0006-normes-cobac-beac.md`.

- **Règles** : un seul fichier, `backend/app/risk/rules.py`, avec texte et lien.
- **Données** : `treasury_regulatory_balance` ; `group_limit` supprimé, `guarantee` ajouté
  (migration 0007).
- **Calculs** : six normes par banque, classes et provisions minimales des créances. Chaque
  attendu des tests est calculé à la main.
- **Cockpit** : page Normes ; Contreparties et Créances alignées sur les textes.
- **À faire avec la conformité** : lire le texte officiel de R-2010/02 et R-2020/01, confirmer le
  traitement des États et les pondérations 2026.

---

## T7 — Documentation : clôture démonstrateur J9–J10

```
RÔLE : Documentation
CONTEXTE : Lire AGENTS.md, docs/decision-register.md, CHANGELOG.md. Démarre une fois
T1.1-T1.3 et T2-T6 fusionnées sur develop.

OBJECTIF UNIQUE : Mettre à jour la documentation de clôture du démonstrateur
(CHANGELOG, registre des décisions, guide de démonstration J9-J10) pour refléter
l'état réellement livré — ne jamais documenter une fonctionnalité non testée.

PÉRIMÈTRE AUTORISÉ :
- CHANGELOG.md
- docs/decision-register.md (ajout de lignes, jamais suppression sans accord)
- docs/agent-workflow/demo-script-j10.md (nouveau : script de démonstration pas à
  pas pour la présentation à Mme ANYIAKA / M. Kouameko)
- README.md (section état d'avancement)

HORS PÉRIMÈTRE :
- Ne pas modifier les spécifications fonctionnelles ou les contrats.
- Ne pas rédiger le dossier de présentation CCA complet (relève d'un lot ultérieur,
  une fois le MVP J45 consolidé) — ici, uniquement le script de démo interne J10 et
  la mise à jour des journaux.

ACCEPTATION :
- CHANGELOG.md liste précisément ce qui a été livré pour le démonstrateur J10
  (F01-F03, F05-F07, F09) et ce qui reste explicitement hors périmètre démo
  (F04, F08 réel, F10, F11 complet, F12).
- docs/demo-script-j10.md contient : jeu de données utilisé, parcours pas à pas
  (5-8 étapes), 2-3 scénarios de placement prêts à l'emploi (0, 2, 4 Md FCFA, cf.
  maquette §5), limites à rappeler explicitement à l'oral (conventions non
  validées, absence de persistance, contrainte fictive).
- docs/decision-register.md reflète l'état réel des entrées « Optimiseur de
  placement », « Prévisions J+1/J+7/J+30 » (toujours « proposition », non livré en
  démo) et « Stack FastAPI » (confirmé opérationnel).

TESTS : (documentation uniquement — vérifier chaque affirmation contre le code et
les résultats de test réels de T1-T6, aucune extrapolation.)

PROCÉDURE :
1. Relire les livrables effectifs de T1.1-T1.3 et T2-T6 (pas les intentions).
2. Rédiger, en ne documentant que ce qui est vérifié par les tests.
3. Faire relire par l'orchestrateur avant diffusion externe.

LIVRABLE : Fichiers mis à jour, script de démo prêt, confirmation qu'aucune
affirmation du document ne dépasse ce qui a été testé.

RAPPEL : Ne jamais présenter une hypothèse comme un résultat validé.
```

---

## Suivi

Chaque ticket a 2 cases : **Implémenté** (livrable produit par l'agent en charge)
et **Revue validée** (verdict `Validé` d'un Reviewer distinct, §4 AGENTS.md — ne
jamais cocher sans ré-exécution réelle des tests par le Reviewer). Noter le
nombre de boucles de rejet si > 0.

| Ticket | Implémenté | Revue validée | Boucles de rejet |
|---|---|---|---|
| T1.1 — Data Engineer (Bronze : landing + registre + lignage) | [x] | [x] | 1 (rejeté puis validé en 2ᵉ revue) |
| T1.2 — Data Engineer (Silver : contrats `pandera` + quarantaine) | [x] | [x] | 1 (rejeté puis validé après correctif) |
| T1.2b — Data Engineer (correctifs migrations + Silver, tests PostgreSQL) | [x] | [ ] | |
| T1.3 — Data Engineer (Gold : publication + `backend/app/data_hub/`) | [x] | [ ] | |
| T2 — Quant/Treasury (Investment Engine) | [x] | [ ] | |
| T3 — Quant/Treasury (Liquidity Engine) | [x] | [ ] | |
| T2b — Quant/Treasury (conventions BTA/OTA, résistance, mobilisable) | [x] | [ ] | |
| T4 — Backend (orchestration + Decision Cockpit) | [x] | [ ] | |
| T5 — Frontend (Cockpit UI) | [x] | [ ] | |
| T6 — QA/Security (cas de référence + CI) | [ ] | [ ] | |
| T8 — Vision groupe (données, API, cockpit) | [x] | [ ] | |
| T9 — Marché réel, contreparties et créances (données, API, cockpit) | [x] | [ ] | |
| T10 — Normes COBAC et BEAC (règles, calculs, cockpit) | [x] | [ ] | |
| T7 — Documentation (clôture démo J10) | [ ] | [ ] | |
