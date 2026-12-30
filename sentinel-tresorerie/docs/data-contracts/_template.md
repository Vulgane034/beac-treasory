# Contrat de donnée — `<nom_dataset>`

- **Propriétaire** : <équipe/agent responsable>
- **Couche(s) concernée(s)** : bronze / silver / gold
- **Version du schéma** : v1 (voir `pipeline/lake/contracts/<nom_dataset>_schema.py`)
- **Historique de compatibilité** : v1 — version initiale
- **Fréquence attendue** : <ex. quotidien, à la demande, par lot de démo>
- **SLA de fraîcheur** : <ex. aucune donnée silver de plus de 24h en usage normal>
- **Classification** : synthetique / interne / confidentiel
- **Consommateurs connus** : <modules ou agents qui lisent ce dataset>
- **Règles de qualité associées** : <référence au schéma pandera + résumé des règles>
- **Rejets connus / limites** : <cas non couverts, hypothèses HYPOTHESE_DEMO>

## Schéma (résumé des champs)

| Champ | Type | Obligatoire | Règle |
|---|---|---|---|
| | | | |

## Notes de gouvernance

- Toute modification non-breaking (ajout de champ optionnel) : mise à jour directe
  de ce document + nouveau test `pandera`.
- Toute modification breaking (suppression/renommage/changement de type) : ADR
  obligatoire, référencée ici.
