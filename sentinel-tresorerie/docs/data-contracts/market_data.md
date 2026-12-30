# Contrat de donnée — `market_observation` et `market_auction`

- **Propriétaire** : Data Engineer
- **Couche(s) concernée(s)** : bronze → silver → gold
- **Version du schéma** : v1 (`pipeline/lake/contracts/market_schema.py`)
- **Classification** : `publique` (données RÉELLES, relevées à la main dans des publications)
- **Emplacement** : `data/reference/marche/`, jamais `data/synthetic/`
- **Consommateurs connus** : `backend/app/market/`, pages Marchés du cockpit
- **Règles de qualité associées** : schémas `MarketObservationSilverSchemaV1` et
  `MarketAuctionSilverSchemaV1` ; une ligne rejetée bloque toute la publication
- **Référence** : `docs/adr/0005-marche-reel-et-risques-fictifs.md`

## Provenance, obligatoire sur chaque ligne

| Champ | Type | Règle |
|---|---|---|
| `source_name` | `string` | Non vide ; une reprise par la presse est nommée comme telle |
| `source_url` | `string` | Commence par `https://` |
| `retrieved_on` | `date` | Jour du relevé |
| `is_synthetic` | `bool` | Toujours `false` |

## `market_observation`

| Champ | Type | Obligatoire | Règle |
|---|---|---|---|
| `observation_id` | `string` | oui | Unique |
| `series` | `string` | oui | `yield_curve`, `money_rate`, `primary_rate`, `primary_coverage`, `outstanding`, `holder_share` ou `secondary_volume` |
| `country` | `string` | oui | État, ou `CEMAC` |
| `item` | `string` | oui | Durée, titre ou mesure |
| `rank` | `int` | oui | Ordre d'affichage, > 0 |
| `tenor_days` | `int` | non | Courbes seulement |
| `period_end` | `date` | oui | Date à laquelle la mesure se rapporte |
| `value` | `decimal` | oui | >= 0 |
| `unit` | `string` | oui | `pct` ou `md_fcfa` (milliards) |

`secondary_volume` est un **cumul depuis le 1er janvier**. Le volume entre deux dates est la
différence de deux cumuls de la même année.

## `market_auction`

| Champ | Type | Obligatoire | Règle |
|---|---|---|---|
| `auction_id` | `string` | oui | Unique |
| `country`, `auction_date`, `tenor_label` | | oui | `tenor_label` vaut « non précisée » si la source ne la donne pas |
| `instrument_type` | `string` | oui | `BTA` ou `OTA` |
| `amount_sought` | `decimal` | oui | FCFA, > 0 |
| `amount_bid`, `amount_awarded` | `decimal` | non | FCFA ; vide = non publié, 0 = rien |
| `avg_rate_pct`, `avg_yield_pct` | `decimal` | non | Taux d'intérêt moyen, rendement moyen |

## Mettre à jour

Ajouter les lignes d'une nouvelle période avec un nouvel identifiant, sans effacer les
anciennes : l'API affiche la plus récente. Relancer `python -m pipeline.lake.run_batch`.
