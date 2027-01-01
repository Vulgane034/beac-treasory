# Gouvernance de la donnée — Treasury Data Hub (bronze/silver/gold)

Référence : ADR 0002 (`docs/adr/0002-datalake-medaillon-etl-elt-gouvernance.md`).
Ce document précise les 4 piliers exigés pour le volet Data Engineer : **lineage**,
**qualité**, **contrats**, **gouvernance**.

## 1. Data lineage

Chaque opération (ingestion bronze, validation/conformité silver, publication
gold) écrit un événement dans `lake.lineage_event` :

| Champ | Type | Description |
|---|---|---|
| `event_id` | UUID | Identifiant unique de l'événement |
| `batch_id` | UUID | Identifiant du lot d'exécution (commun à toutes les étapes d'un même run) |
| `dataset` | `string` | Nom logique du jeu de données (ex. `treasury_cash_flow`) |
| `layer` | `bronze` \| `silver` \| `gold` | Couche concernée |
| `operation` | `ingest` \| `validate` \| `transform` \| `publish` | Nature de l'opération |
| `upstream_ref` | `string` | Référence de la source immédiate (fichier bronze, table silver, ...) |
| `row_count` | `int` | Nombre de lignes traitées |
| `checksum` | `string` (MD5/SHA-256) | Empreinte du contenu traité |
| `actor` | `string` | Processus ou utilisateur à l'origine de l'opération |
| `started_at` / `finished_at` | `timestamptz` | Horodatage de l'opération |
| `status` | `success` \| `failed` \| `partial` | Résultat |

**Règle** : aucune donnée ne passe d'une couche à l'autre sans un `lineage_event`
correspondant. Les logs structurés (`structlog`, `pipeline/common/logging.py`)
portent le même `batch_id` pour permettre la corrélation log ↔ lignage.

**Traçabilité d'un chiffre** : depuis le Cockpit, tout chiffre doit pouvoir
remonter : gold → silver (via `lineage_event.upstream_ref`) → bronze
(`lake.bronze_registry`) → fichier/source d'origine. C'est le prolongement, au
niveau du Data Hub, du principe de traçabilité déjà exigé par le cadrage
(`docs/functional-spec.md` §5, `DecisionBrief.data_sources`).

## 2. Data quality

- **Outil** : [`pandera`](https://pandera.readthedocs.io/) — schémas de validation
  déclaratifs sur DataFrame pandas, versionnés comme du code dans
  `pipeline/lake/contracts/`.
- **Principe** : toute transition Bronze → Silver passe par un schéma `pandera`
  nommé et versionné (ex. `CashFlowSilverSchemaV1`). Une violation :
  1. n'interrompt jamais tout le lot (isolation ligne par ligne autant que possible) ;
  2. place la ou les lignes en défaut dans `silver.quarantine` avec la raison
     structurée (`{dataset, batch_id, row_ref, rule, message}`) ;
  3. est comptée dans le rapport de qualité retourné par le pipeline (jamais un
     échec silencieux — reprend l'exigence F02 du cadrage).
- **Règles minimales** (reprises de `docs/agent-workflow/backlog-demonstrateur-j1-j10.md`,
  tâche Data Hub) : schéma/types, unicité des identifiants, dates dans la période
  attendue, montants ≥ 0 (sauf champs signés explicitement documentés), devise
  valide (`XAF`), cohérence direction/montant.
- **Mesure** : taux de lignes rejetées par lot, par dataset et par règle, exposé
  dans le rapport de qualité (`QualityReport`, cf. backlog) — sert aussi
  d'indicateur de gouvernance (une source avec un taux de rejet élevé et durable
  doit être requalifiée, pas seulement filtrée en continu).

## 3. Data contracts

Chaque dataset ingéré dispose d'un contrat documentaire dans
`docs/data-contracts/<dataset>.md`, suivant le gabarit `docs/data-contracts/_template.md` :

- **Propriétaire** (qui répond des changements de structure/contenu)
- **Version du schéma** et historique de compatibilité (breaking / non-breaking)
- **Fréquence attendue** (ex. quotidien, à la demande) et **SLA de fraîcheur**
- **Classification** : `synthetique` / `interne` / `confidentiel`
- **Consommateurs connus** (modules/équipes qui lisent ce dataset en silver/gold)
- **Règles de qualité associées** (référence au schéma `pandera`)

**Règle d'évolution** : un changement de contrat (champ ajouté de façon
non-breaking excepté) suit la même discipline que les contrats API
(`docs/api-contracts.md` §3) : proposition explicite, ADR si structurant, mise à
jour du schéma `pandera` et du contrat documentaire en même temps.

## 4. Data gouvernance

- **Catalogue** : `docs/data-catalog.md` liste tous les datasets connus (bronze →
  silver → gold), leur propriétaire, leur classification et leur politique de
  rétention.
- **Classification et accès** :

  | Couche | Classification par défaut | Accès |
  |---|---|---|
  | Bronze | Brut, non garanti — hérite de la classification de la source | Rôle technique interne `data_engineer` et `admin` uniquement ; jamais exposé par l'API `/api/v1/*` |
  | Silver | Validé, pas encore agrégé métier | `data_engineer`, `admin` ; lecture exceptionnelle `auditor` à des fins de contrôle |
  | Gold | Prêt pour l'usage métier | Rôles métier existants (`analyst`, `validator`, `auditor`) via les endpoints déjà figés |

- **Rétention** : par défaut, bronze conservé intégralement (immuable, faible
  volume en phase démo) ; silver et gold reconstruits à la demande depuis bronze
  (pas de politique de purge nécessaire tant que le volume reste celui d'un
  démonstrateur). À revoir explicitement si des données internes CCA sont un jour
  autorisées (règle de minimisation du cadrage, `AGENTS.md` §2.4).
- **Rôle technique `data_engineer`** : ajout **interne** au RBAC
  (`backend/app/core/security.py`), distinct des rôles métier de
  `docs/functional-spec.md` §2. Il ne doit jamais apparaître comme option sur un
  endpoint `/api/v1/*` destiné aux utilisateurs métier.
