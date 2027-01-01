# Contrat de donnée — `treasury_counterparty` et `treasury_exposure`

- **Propriétaire** : Data Engineer
- **Couche(s) concernée(s)** : bronze → silver → gold
- **Version du schéma** : v2, sans `group_limit` et avec `guarantee` (`pipeline/lake/contracts/exposure_schema.py`)
- **Classification** : `synthetique` (HYPOTHESE_DEMO : montants et retards inventés, y
  compris pour les États cités)
- **Consommateurs connus** : `backend/app/risk/`, pages Contreparties et Créances
- **Règles de qualité associées** : un engagement sans contrepartie connue, ou sans position de
  sa banque au même arrêté, bloque la publication gold
- **Référence** : `docs/adr/0005-marche-reel-et-risques-fictifs.md`,
  `docs/adr/0006-normes-cobac-beac.md`

## `treasury_counterparty`

| Champ | Type | Obligatoire | Règle |
|---|---|---|---|
| `counterparty_id` | `string` | oui | Unique |
| `counterparty_name`, `country` | `string` | oui | Non vides |
| `counterparty_type` | `string` | oui | `sovereign`, `bank`, `corporate` ou `retail` |
| `is_synthetic` | `bool` | oui | Toujours `true` |

## `treasury_exposure`

| Champ | Type | Obligatoire | Règle |
|---|---|---|---|
| `exposure_id` | `string` | oui | Unique |
| `entity_id`, `counterparty_id` | `string` | oui | Doivent exister dans leur jeu |
| `as_of_date` | `date` | oui | Même arrêté que la position |
| `product` | `string` | oui | `government_security`, `interbank_loan` ou `customer_loan` |
| `amount` | `decimal` | oui | FCFA, > 0 |
| `days_past_due` | `int` | oui | >= 0 ; 0 = à jour |
| `provision_amount` | `decimal` | oui | FCFA, entre 0 et `amount` |
| `guarantee` | `string` | oui | `none`, `types_1_2` (dépôt, titres d'État) ou `types_3_5` (contre-garantie de banque ou multilatérale, hypothèque) : R-2018/01, art. 19 |
| `is_synthetic` | `bool` | oui | Toujours `true` |
