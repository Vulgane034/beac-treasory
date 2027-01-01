# Catalogue de données — SENTINEL TREASURY & ALM

Référence : `docs/data-governance.md` §4. Un dataset = une ligne par couche
effectivement matérialisée.

| Dataset | Couche | Propriétaire | Classification | Rétention | Contrat |
|---|---|---|---|---|---|
| `treasury_entity` | bronze → silver → gold | Data Engineer | synthetique | idem `treasury_cash_flow` | [`docs/data-contracts/treasury_entity.md`](data-contracts/treasury_entity.md) |
| `treasury_cash_flow` | bronze → silver → gold | Data Engineer | synthetique | Bronze conservé intégralement ; silver/gold reconstruits à la demande | [`docs/data-contracts/treasury_cash_flow.md`](data-contracts/treasury_cash_flow.md) |
| `treasury_cash_position` | bronze → silver → gold | Data Engineer | synthetique | idem | [`docs/data-contracts/treasury_cash_position.md`](data-contracts/treasury_cash_position.md) |
| `treasury_instrument_catalog` | bronze → silver → gold | Data Engineer / Quant-Treasury | synthetique | idem | [`docs/data-contracts/treasury_instrument_catalog.md`](data-contracts/treasury_instrument_catalog.md) |
| `treasury_counterparty`, `treasury_exposure` | bronze → silver → gold | Data Engineer | synthetique | idem | [`docs/data-contracts/treasury_exposure.md`](data-contracts/treasury_exposure.md) |
| `treasury_regulatory_balance` | bronze → silver → gold | Data Engineer | synthetique | idem | [`docs/data-contracts/treasury_regulatory_balance.md`](data-contracts/treasury_regulatory_balance.md) |
| `market_observation`, `market_auction` | bronze → silver → gold | Data Engineer | **publique (réelle)** | idem | [`docs/data-contracts/market_data.md`](data-contracts/market_data.md) |

**Règle** : toute nouvelle source (y compris une future source BEAC réelle ou des
données internes CCA sous accord écrit) doit apparaître ici avant toute ingestion
en bronze, avec un contrat associé — pas d'exception, y compris pour un test
ponctuel.
