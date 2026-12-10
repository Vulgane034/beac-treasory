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
| `POST` | `/api/v1/scenarios/simulate` | Simulation déterministe `ScenarioInput -> ScenarioResult` | `analyst` |

*(Les endpoints Data Hub, Catalogue BTA/OTA, Prévisions J+1/J+7/J+30, Fiches de décision et Audit seront ajoutés au fil des jalons J3–J38 selon les User Stories validées.)*

## 3. Règle d'évolution des contrats

Toute modification d'un champ obligatoire, d'un type ou d'une unité dans `ScenarioInput` ou `ScenarioResult` exige :
1. Une proposition explicite validée par l'orchestrateur humain.
2. La régénération des schémas dans `schemas/`.
3. La mise à jour des tests de contrat (`backend/tests/test_contracts.py`) et des types frontend.
