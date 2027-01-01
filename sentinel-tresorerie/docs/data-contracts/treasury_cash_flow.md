# Contrat de donnée — `treasury_cash_flow`

- **Propriétaire** : Data Engineer (agent/équipe en charge du Treasury Data Hub)
- **Couche(s) concernée(s)** : bronze → silver → gold (`gold.cash_flow`, alimente
  l'entité `CashFlow` de `docs/data-dictionary.md`)
- **Version du schéma** : v1 (`pipeline/lake/contracts/cash_flow_schema.py`)
- **Historique de compatibilité** : v1 — version initiale, démonstrateur J3-J10
- **Fréquence attendue** : par lot, à la demande (démo) ; cible quotidienne en MVP
- **SLA de fraîcheur** : aucune exigence stricte en phase démo (données synthétiques
  générées à la demande) ; à définir avec le métier avant tout usage réel
- **Classification** : `synthetique` (HYPOTHESE_DEMO — jamais de donnée interne CCA
  sans accord écrit, cf. `AGENTS.md` §2.5)
- **Consommateurs connus** : `backend/app/liquidity/` (projection), `backend/app/decision/`
  (comparaison de scénarios)
- **Règles de qualité associées** : schéma `pandera` `CashFlowSilverSchemaV1`
  (unicité `flow_id`, `flow_date` dans l'horizon de démo, `amount >= 0`, `direction`
  ∈ {inflow, outflow}, `currency == "XAF"`)
- **Rejets connus / limites** : aucune détection de doublon inter-fichiers hors
  `flow_id` ; aucune réconciliation avec une source tierce en phase démo.

## Schéma (résumé des champs)

| Champ | Type | Obligatoire | Règle |
|---|---|---|---|
| `flow_id` | `string` | oui | Unique dans le dataset |
| `flow_date` | `date` | oui | Dans l'horizon de la position (`as_of_date` à `as_of_date + forecast_horizon_days`) |
| `direction` | `enum` | oui | `inflow` ou `outflow` |
| `amount` | `decimal` | oui | `>= 0` |
| `currency` | `string` | oui | `XAF` |
| `category` | `string` | oui | Libre, non vide |
| `certainty` | `enum` | oui | `contractual` ou `behavioral` |
| `source_dataset` | `string` | oui | Identique à celui de la position associée (contrôlé en gold) |
| `is_synthetic` | `bool` | oui | Toujours `true` en phase démo |

## Notes de gouvernance

- Toute modification non-breaking (ajout de champ optionnel) : mise à jour directe
  de ce document + nouveau test `pandera`.
- Toute modification breaking (suppression/renommage/changement de type) : ADR
  obligatoire, référencée ici.
