# Jeux de données synthétiques (`data/synthetic/`)

Tous les fichiers de ce répertoire sont **purement synthétiques et reproductibles**.
Ils ne contiennent aucune donnée interne CCA Bank ni donnée client.

- Chaque jeu doit documenter son script générateur, sa graine aléatoire (`seed`), sa date de génération et ses hypothèses.
- Toute donnée issue de ce dossier doit être affichée avec un avertissement explicite dans le cockpit.

## Jeu `synthetic_treasury_v1_20270104`

| Élément | Valeur |
|---|---|
| Générateur | `python -m scripts.generate_synthetic_data` |
| Graine | `20270104` |
| Date d'arrêté fictive | 4 janvier 2027 (toujours un lundi) |
| Généré le | 28 décembre 2026 |
| `treasury_entity.csv` | 4 banques fictives : A (Cameroun), B (Gabon), C (Congo), D (Tchad) |
| `treasury_cash_position.csv` | 4 positions, 48,5 Md FCFA disponibles, dont 38 Md mobilisables |
| `treasury_cash_flow.csv` | 204 flux sur 30 jours, besoins nets de 16,9 Md |
| `treasury_instrument_catalog.csv` | 2 BTA (13 et 52 semaines), 1 OTA (2 ans), émetteur `DEMO` |
| `treasury_counterparty.csv` | 12 contreparties fictives |
| `treasury_exposure.csv` | 34 engagements, 285,85 Md, dont 128,75 Md de crédits aux clients |
| `treasury_regulatory_balance.csv` | Postes de bilan des 4 banques, pour les normes COBAC et BEAC |

Les montants prêtés aux États sont inventés, même si les États portent leur vrai nom. Le jeu est
construit pour que la Banque C enfreigne trois normes (liquidité, réserves, limite par client) et
manque de provisions, et pour que la Banque D ne tienne son seuil que si ses crédits sont
remboursés. Les vraies données de marché sont dans `data/reference/marche/`.

**Hypothèses (HYPOTHESE_DEMO)** : montants, catégories, calendrier, taux et frais
sont inventés. Les conventions (ACT/360 pour les BTA, ACT/ACT pour les OTA) viennent de
documents BEAC de 2020 et restent à valider. Les profils sont construits, non observés.

| Banque | Disponible | Point bas | À J+30 | Rôle dans la démonstration |
|---|---|---|---|---|
| A | 10 Md | 2,9 Md à J+25 | 3,5 Md | Cas du cadrage : placer sans créer de tension |
| B | 28 Md | 21,5 Md à J+18 | 25 Md | Excédent |
| C | 6,5 Md | -0,8 Md à J+17 | 1,3 Md | Déficit caché par le total du groupe |
| D | 4 Md | 0,55 Md à J+22 | 1,8 Md | Juste au-dessus du seuil fictif |

Pour la Banque A, la liquidité
descend à 2,9 Md à J+25 puis remonte à 3,5 Md à J+30. Ce creux sert à montrer qu'un
placement jugé seulement à J+30 peut créer une tension avant. Les jours fériés sont ignorés.

## Charger le jeu dans la base

```bash
alembic upgrade head
python -m pipeline.lake.run_batch
```
