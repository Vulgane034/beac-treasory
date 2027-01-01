# ADR 0004 — Vision groupe : plusieurs banques dans la couche de données

- **Date** : 2026-12-30
- **Statut** : Proposé (branche `feat/t8-vision-groupe`), à confirmer par le porteur
- **Référence** : demande du porteur (« vision de la trésorerie d'un groupe »), ticket T8,
  `docs/metier/points-a-valider.md` (question 4)

## Contexte

Le Data Hub n'acceptait qu'une position par date d'arrêté. Une Direction de Trésorerie de
groupe suit plusieurs banques, et un total peut cacher une banque en déficit.

## Décision

1. **Nouveau jeu `treasury_entity`** (identifiant, nom, pays), de bronze à gold.
2. **`entity_id` obligatoire dans `treasury_cash_position`**. Gold accepte une position par
   date **et par entité**.
3. **Pas d'`entity_id` dans `treasury_cash_flow`** : `source_dataset` relie déjà chaque flux
   à sa position, donc à son entité. Le dupliquer ouvrirait la porte à des contradictions.
4. **`ScenarioInput` et `ScenarioResult` restent inchangés.** La banque concernée est donnée
   par le paramètre d'URL `entity_id`, obligatoire dès que le groupe en compte plusieurs.
5. **Chaque banque est jugée seule.** Le total du groupe n'a pas de verdict : un excédent ne
   couvre une autre banque que si un transfert est possible.
6. **Une entité sans position est signalée**, et n'est jamais comptée pour zéro.

## Conséquences

- La migration 0005 marque les positions existantes `NON_RATTACHEE`. La publication gold est
  refusée jusqu'à ce que le lot soit rejoué avec le nouveau fichier.
- Le retour à 0004 vide `gold.cash_position` et `gold.cash_flow`, reconstruits depuis silver.

## Limites connues

- Les flux entre banques du groupe ne sont pas éliminés du total : rien ne permet encore de
  les reconnaître. Le jeu fictif n'en contient pas. À traiter avant toute donnée réelle.
- Une seule devise (XAF). Le même seuil fictif s'applique à toutes les banques.
- La possibilité de transfert entre banques est à valider avec la Trésorerie.
