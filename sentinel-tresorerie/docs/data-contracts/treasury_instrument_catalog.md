# Contrat de donnée — `treasury_instrument_catalog`

- **Propriétaire** : Data Engineer / Quant-Treasury (catalogue BTA/OTA de démo)
- **Couche(s) concernée(s)** : bronze → silver → gold (`gold.instrument`,
  alimente l'entité `Instrument` de `docs/data-dictionary.md`)
- **Version du schéma** : v1 (`pipeline/lake/contracts/instrument_schema.py`)
- **Historique de compatibilité** : v1 — version initiale, démonstrateur J3-J10
- **Fréquence attendue** : par lot, à la demande (démo)
- **SLA de fraîcheur** : aucune exigence stricte en phase démo
- **Classification** : `synthetique` (HYPOTHESE_DEMO — conventions de marché non
  validées par un spécialiste, cf. backlog T2)
- **Consommateurs connus** : `backend/app/investment/`, `backend/app/liquidity/`
- **Règles de qualité associées** : schéma `pandera` `InstrumentSilverSchemaV1`
  (unicité `instrument_id`, `instrument_type` ∈ {BTA, OTA}, `tenor_days > 0` (entier),
  `rate_pct >= 0`, `fee_bps >= 0`, `price_pct >= 0` si renseigné (optionnel),
  `day_count_convention` non vide, contrainte croisée `maturity_date > issue_date`)
- **Rejets connus / limites** : `day_count_convention` (« ACT/360 » pour les BTA,
  « ACT/ACT » pour les OTA) est une hypothèse de démo (cf. backlog T2b, `AGENTS.md` règle 1) — **le schéma n'impose
  pas ces valeurs**, seule sa présence (non vide) est exigée ; la
  conformité au standard réel reste à valider avec un spécialiste marché avant
  tout usage réel.

## Schéma (résumé des champs)

| Champ | Type | Obligatoire | Règle |
|---|---|---|---|
| `instrument_id` | `string` | oui | Unique |
| `instrument_type` | `enum` | oui | `BTA` ou `OTA` |
| `issuer_country` | `string` | oui | Non vide |
| `nominal_unit` | `decimal` | oui | `>= 0` |
| `tenor_days` | `int` | oui | `> 0` |
| `rate_pct` | `decimal` | oui | `>= 0` |
| `price_pct` | `decimal` | non | `>= 0` si renseigné |
| `issue_date` | `date` | oui | |
| `maturity_date` | `date` | oui | `> issue_date` |
| `day_count_convention` | `string` | oui | Non vide — `HYPOTHESE_DEMO : "ACT/360" (BTA), "ACT/ACT" (OTA)` |
| `fee_bps` | `decimal` | oui | `>= 0` |
| `is_synthetic` | `bool` | oui | Toujours `true` en phase démo |

## Notes de gouvernance

- Toute modification non-breaking (ajout de champ optionnel) : mise à jour directe
  de ce document + nouveau test `pandera`.
- Toute modification breaking (suppression/renommage/changement de type) : ADR
  obligatoire, référencée ici.
