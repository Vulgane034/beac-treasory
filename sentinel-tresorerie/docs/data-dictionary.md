# Dictionnaire de données initial — SENTINEL TREASURY & ALM

Toutes les entités portent un identifiant explicite, une traçabilité de source (`source_dataset`, `is_synthetic`), et utilisent les unités canoniques : montants en **FCFA**, durées en **jours**, taux exprimés en **pourcentage décimal** (ex. `4.8` pour `4,8 %`) sauf mention explicite contraire.

## Entités du domaine (Section 6 du cadrage)

| Entité | Description | Attributs clés initiaux |
|---|---|---|
| **GroupEntity** | Banque ou filiale du groupe (ADR 0004) | `entity_id`, `entity_name`, `country`, `is_synthetic` |
| **Counterparty** | Contrepartie fictive (ADR 0005) | `counterparty_id`, `counterparty_name`, `counterparty_type`, `country`, `is_synthetic` |
| **RegulatoryBalance** | Postes de bilan fictifs pour les normes COBAC et BEAC (ADR 0006) | `balance_id`, `entity_id`, `as_of_date`, `net_own_funds`, `risk_weighted_assets`, dépôts, tirages, engagements, ressources et emplois longs, `reserve_average_balance` |
| **Exposure** | Engagement fictif d'une banque sur une contrepartie | `exposure_id`, `entity_id`, `counterparty_id`, `as_of_date`, `product`, `amount`, `days_past_due`, `provision_amount`, `guarantee`, `is_synthetic` |
| **MarketObservation** | Mesure publique réelle : courbe, taux, encours, volume | `series`, `country`, `item`, `tenor_days`, `period_end`, `value`, `unit`, `source_name`, `source_url`, `retrieved_on` |
| **MarketAuction** | Résultat public réel d'une adjudication | `auction_id`, `country`, `auction_date`, `instrument_type`, `tenor_label`, `amount_sought`, `amount_bid`, `amount_awarded`, `avg_rate_pct`, `avg_yield_pct`, `source_name`, `source_url`, `retrieved_on` |
| **CashPosition** | Position de liquidité d'une entité à une date d'arrêté | `position_id`, `entity_id`, `as_of_date`, `currency` (`XAF`), `available_liquidity`, `mobilizable_liquidity`, `source_dataset`, `is_synthetic` |
| **CashFlow** | Flux de trésorerie attendu ou historique | `flow_id`, `flow_date`, `direction` (`inflow`/`outflow`), `amount`, `currency`, `category`, `certainty` (`contractual`/`behavioral`), `source_dataset` |
| **Maturity** | Échéance d'un actif, passif ou instrument détenu | `maturity_id`, `instrument_ref`, `maturity_date`, `principal_amount`, `coupon_amount`, `currency` |
| **Instrument** | Instrument éligible du catalogue (BTA/OTA de démonstration) | `instrument_id`, `instrument_type` (`BTA`/`OTA`), `issuer_country`, `nominal_unit`, `tenor_days`, `rate_pct`, `price_pct`, `issue_date`, `maturity_date`, `day_count_convention`, `fee_bps`, `is_synthetic` |
| **Scenario** | Paramètres d'une simulation de placement sous contrainte de liquidité | `scenario_id`, `name`, `as_of_date`, `currency`, `available_liquidity`, `forecast_horizon_days`, `proposed_investments`, `constraints_version`, `created_by` |
| **Constraint** | Règle ou seuil de liquidité / concentration (validé par le métier) | `constraint_id`, `version`, `code`, `label`, `metric`, `operator`, `threshold_value`, `unit`, `validation_status` (`HYPOTHESE_DEMO` / `VALIDE_METIER`) |
| **Forecast** | Projection indicative de liquidité par horizon (`J+1`, `J+7`, `J+30`) | `forecast_id`, `as_of_date`, `horizon_days`, `projected_liquidity`, `lower_bound`, `upper_bound`, `model_name`, `model_version`, `metrics` (`MAE`/`WAPE`/`bias`) |
| **DecisionBrief** | Fiche de décision explicable générée à partir d'un scénario | `brief_id`, `scenario_id`, `entity_id`, `as_of_date`, `generated_at`, `calculation_version`, `constraints_version`, `opening_situation`, `stress_test`, `assumptions`, `data_sources`, `compared_options`, `impacts`, `constraint_breaches`, `limits`, `status` (`draft`/`submitted`/`approved`/`rejected`), `validator_id`, `validated_at`, `validator_comment` |

## Conventions de nommage et types

- **Montants** : `NUMERIC(18, 2)` en PostgreSQL, `Decimal` côté calcul financier.
- **Dates** : format ISO 8601 (`YYYY-MM-DD`), horodatages en UTC (`TIMESTAMPTZ`).
- **Devises** : code ISO 4217 (`XAF` pour Franc CFA CEMAC).
- **Étiquettes de démonstration** : tout jeu synthétique doit inclure `is_synthetic = true` et une référence vers son générateur/version dans `data/synthetic/`.
