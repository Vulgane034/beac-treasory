# Contrat de donnée — `treasury_entity`

- **Propriétaire** : Data Engineer
- **Couche(s) concernée(s)** : bronze → silver → gold (`gold.entity`)
- **Version du schéma** : v1 (`pipeline/lake/contracts/entity_schema.py`)
- **Classification** : `synthetique` (HYPOTHESE_DEMO : banques fictives, sans lien avec CCA)
- **Consommateurs connus** : `backend/app/decision/group.py`, cockpit
- **Règles de qualité associées** : schéma `pandera` `EntitySilverSchemaV1` ; une position
  rattachée à une entité absente de ce jeu bloque la publication gold
- **Référence** : `docs/adr/0004-vision-groupe-multi-entites.md`

## Schéma

| Champ | Type | Obligatoire | Règle |
|---|---|---|---|
| `entity_id` | `string` | oui | Unique dans le dataset |
| `entity_name` | `string` | oui | Non vide |
| `country` | `string` | oui | Non vide |
| `is_synthetic` | `bool` | oui | Toujours `true` en phase démo |
