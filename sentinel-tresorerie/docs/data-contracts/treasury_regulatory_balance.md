# Contrat de donnée — `treasury_regulatory_balance`

- **Propriétaire** : Data Engineer
- **Couche(s) concernée(s)** : bronze → silver → gold (`gold.regulatory_balance`)
- **Version du schéma** : v1 (`pipeline/lake/contracts/regulatory_balance_schema.py`)
- **Classification** : `synthetique` (HYPOTHESE_DEMO : montants inventés)
- **Consommateurs connus** : `backend/app/risk/norms.py` et `report.py`, page Normes
- **Règles de qualité associées** : un seul bilan par banque et par arrêté ; un bilan sans
  position, ou une banque exposée sans bilan, bloque la publication gold
- **Référence** : `docs/adr/0006-normes-cobac-beac.md`

| Champ | Règle | Sert à |
|---|---|---|
| `balance_id` | Unique | |
| `entity_id`, `as_of_date` | Même arrêté que la position | |
| `net_own_funds` | > 0 | Limite par client, grands risques, fonds propres |
| `risk_weighted_assets` | > 0 | Fonds propres |
| `sight_deposits` | > 0 | Liquidité, réserves |
| `savings_deposits` | >= 0 | Liquidité, réserves |
| `term_deposits` | >= 0 | Réserves |
| `term_deposits_under_1m` | Entre 0 et `term_deposits` | Liquidité |
| `central_bank_drawing_rights` | >= 0 | Liquidité |
| `customer_loans_due_under_1m` | >= 0 | Liquidité |
| `customer_debit_accounts` | >= 0 | Liquidité |
| `off_balance_commitments` | >= 0 | Liquidité |
| `long_term_resources` | >= 0 | Transformation (plus de 5 ans) |
| `long_term_uses` | > 0 | Transformation (plus de 5 ans) |
| `reserve_average_balance` | >= 0 | Réserves, moyenne de la période |
| `is_synthetic` | Toujours `true` | |

Tous les montants sont en FCFA (`decimal`).
