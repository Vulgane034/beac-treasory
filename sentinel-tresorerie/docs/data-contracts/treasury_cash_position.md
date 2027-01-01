# Contrat de donnée — `treasury_cash_position`

- **Propriétaire** : Data Engineer (agent/équipe en charge du Treasury Data Hub)
- **Couche(s) concernée(s)** : bronze → silver → gold (`gold.cash_position`,
  alimente l'entité `CashPosition` de `docs/data-dictionary.md`)
- **Version du schéma** : v1 (`pipeline/lake/contracts/cash_position_schema.py`)
- **Historique de compatibilité** : v1 — version initiale, démonstrateur J3-J10 ;
  `entity_id` ajouté et obligatoire le 2026-12-30 (ADR 0004)
- **Fréquence attendue** : par lot, à la demande (démo) ; cible quotidienne en MVP
- **SLA de fraîcheur** : aucune exigence stricte en phase démo (données synthétiques
  générées à la demande) ; à définir avec le métier avant tout usage réel
- **Classification** : `synthetique` (HYPOTHESE_DEMO — jamais de donnée interne CCA
  sans accord écrit, cf. `AGENTS.md` §2.5)
- **Consommateurs connus** : `backend/app/liquidity/` (projection), `backend/app/decision/`
  (comparaison de scénarios)
- **Règles de qualité associées** : schéma `pandera` `CashPositionSilverSchemaV1`
  (unicité `position_id`, `available_liquidity >= 0`, `mobilizable_liquidity >= 0`,
  contrainte croisée `mobilizable_liquidity <= available_liquidity`,
  `currency == "XAF"`)
- **Rejets connus / limites** : une seule position par `as_of_date` et par
  `entity_id` ; aucune réconciliation avec
  une source tierce en phase démo.

## Schéma (résumé des champs)

| Champ | Type | Obligatoire | Règle |
|---|---|---|---|
| `position_id` | `string` | oui | Unique dans le dataset |
| `entity_id` | `string` | oui | Banque ou filiale, présente dans `treasury_entity` |
| `as_of_date` | `date` | oui | Date d'arrêté ; une position par date et par entité |
| `currency` | `string` | oui | `XAF` |
| `available_liquidity` | `decimal` | oui | `>= 0` |
| `mobilizable_liquidity` | `decimal` | oui | `>= 0`, `<= available_liquidity` |
| `source_dataset` | `string` | oui | Une seule position par valeur ; relie la position à ses flux |
| `is_synthetic` | `bool` | oui | Toujours `true` en phase démo |

## Notes de gouvernance

- Toute modification non-breaking (ajout de champ optionnel) : mise à jour directe
  de ce document + nouveau test `pandera`.
- Toute modification breaking (suppression/renommage/changement de type) : ADR
  obligatoire, référencée ici.
