# Contrats API et inter-agents — SENTINEL TREASURY & ALM

## 1. Contrats inter-agents de référence (Section 9.1)

Les modules `data_hub`, `liquidity`, `investment`, `decision`, l'API FastAPI et le frontend TypeScript s'appuient sur deux contrats pivots versionnés (implémentés dans `backend/app/api/schemas.py` et exportés en JSON Schema dans `schemas/`).

### `ScenarioInput`

| Champ | Type | Description |
|---|---|---|
| `scenario_id` | `string` | Identifiant unique du scénario |
| `as_of_date` | `date` (`YYYY-MM-DD`) | Date d'arrêté de la position |
| `currency` | `string` (défaut `XAF`) | Devise de référence |
| `available_liquidity` | `Decimal` (`>= 0`) | Liquidité disponible au départ (FCFA) |
| `forecast_horizon_days` | `int` (`> 0`, ex. `30`) | Horizon de projection en jours |
| `expected_flows` | `list[ExpectedFlowItem]` | Flux nets ou détaillés attendus sur l'horizon |
| `proposed_investments` | `list[ProposedInvestmentItem]` | Placements simulés (instrument, montant, taux/prix, échéance, frais/financement) |
| `constraints_version` | `string` | Version du jeu de contraintes appliqué |

### `ScenarioResult`

| Champ | Type | Description |
|---|---|---|
| `scenario_id` | `string` | Identifiant du scénario évalué |
| `liquidity_by_horizon` | `list[HorizonLiquidityPoint]` | Courbe de liquidité projetée vs besoins (base et post-placement) |
| `investment_metrics` | `InvestmentMetrics` | Montant placé total, rendement brut/net pondéré, frais, liquidité résiduelle |
| `constraint_breaches` | `list[ConstraintBreach]` | Liste des contraintes dépassées ou avertissements |
| `assumptions` | `list[str]` | Hypothèses explicites utilisées dans le calcul |
| `calculation_version` | `string` | Version sémantique du moteur de calcul |
| `generated_at` | `datetime` (UTC ISO 8601) | Horodatage de génération |

## 2. Endpoints API v1 (préfixe `/api/v1`)

| Méthode | Chemin | Description | Rôle minimal |
|---|---|---|---|
| `GET` | `/health` | État du service et version | Public (technique) |
| `GET` | `/api/v1/contracts/meta` | Métadonnées des contrats et versions actives | Authentifié |
| `GET` | `/api/v1/treasury/group` | Vision groupe : chaque banque jugée seule, total, manque à couvrir, résistance, entités sans position | `analyst`, `validator`, `auditor` |
| `GET` | `/api/v1/treasury/flows` | Flux par jour et par nature, échéances contractuelles. Sans `entity_id` : tout le groupe | `analyst`, `validator`, `auditor` |
| `GET` | `/api/v1/treasury/situation` | Dernière position publiée (ou `as_of_date`), catalogue, contraintes actives, projection sans placement (`horizon_days`, 30 par défaut) | `analyst`, `validator`, `auditor` |
| `POST` | `/api/v1/scenarios/simulate` | Simulation déterministe `ScenarioInput -> ScenarioResult` | `analyst`, `validator` |
| `GET` | `/api/v1/decisions/{scenario_id}/brief` | Fiche de décision (`DecisionBrief`) de la dernière simulation du scénario | `analyst`, `validator`, `auditor` |

### Règles de `/scenarios/simulate`

- **`entity_id`** (paramètre d'URL) : banque qui place. Obligatoire dès que le groupe en compte
  plusieurs, sinon `422`. Même règle pour `/treasury/situation`.
- **Flux** : si `expected_flows` est absent, les flux publiés à la date d'arrêté sont utilisés.
  Une liste fournie, même vide, les remplace. Tout écart avec les données publiées
  (disponible, flux, caractéristiques d'un titre) apparaît dans `assumptions`, préfixé `SAISIE`.
- **`constraints_version`** : `v0.1-demo` est la seule version connue (seuil fictif de
  500 M FCFA, `HYPOTHESE_DEMO`). Une autre valeur est refusée.
- **`MIN_LIQUIDITY_FLOOR`** : le point bas de l'horizon passe sous le seuil (`breach`) ou en
  approche à moins de 20 % (`warning`). La fiche reste disponible.
- **`MAX_MOBILIZABLE_LIQUIDITY`** (`breach`) : montant et frais dépassent le mobilisable. Le
  placement est bloqué : le résultat l'explique, mais aucune fiche n'est produite.

| Code HTTP | Cas |
|---|---|
| `404` | Aucune position publiée à cette date ; fiche d'un scénario non simulé |
| `409` | Fiche demandée pour un placement bloqué |
| `422` | Entrée invalide, flux antérieur à l'arrêté, version de contraintes inconnue |
| `503` | Base indisponible ou jeu de données non chargé |

Les fiches sont gardées en mémoire (200 au plus) : elles disparaissent au redémarrage, et une
nouvelle simulation du même `scenario_id` remplace la précédente. Les montants sont sérialisés
en chaînes de caractères, pour ne pas perdre de précision.

### Marché et risques

- **`GET /market/overview`** : courbes, taux, adjudications et marché secondaire. Données
  **réelles** ; chaque ligne porte `source_name`, `source_url` et `retrieved_on`. Un chiffre non
  publié vaut `null`.
- **`GET /risk/exposures?as_of_date=&horizon_days=`** : engagements par contrepartie en
  part des fonds propres de chaque banque, crédits classés selon R-2018/01, et point bas de chaque banque si aucun crédit n'est
  remboursé. Données **fictives**.
- **`GET /risk/norms?as_of_date=`** : six normes COBAC et BEAC par banque, avec leur texte, leur
  marge en FCFA, le détail du rapport de liquidité et les points à confirmer. `404` si une
  banque n'a pas de bilan.

*(Les endpoints Data Hub, Catalogue BTA/OTA, Prévisions J+1/J+7/J+30, validation des fiches et Audit seront ajoutés au fil des jalons J3–J38 selon les User Stories validées.)*

## 3. Types du frontend

`frontend/src/services/api-types.ts` est généré, jamais modifié à la main. Après un changement
de l'API : `python -m scripts.export_schemas`, puis `npm run types` dans `frontend/`.

## 4. Règle d'évolution des contrats

Toute modification d'un champ obligatoire, d'un type ou d'une unité dans `ScenarioInput` ou `ScenarioResult` exige :
1. Une proposition explicite validée par l'orchestrateur humain.
2. La régénération des schémas dans `schemas/`.
3. La mise à jour des tests de contrat (`backend/tests/test_contracts.py`) et des types frontend.
