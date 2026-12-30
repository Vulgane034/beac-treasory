# ADR 0005 — Données de marché réelles, contreparties et créances fictives

- **Date** : 2026-12-30
- **Statut** : Proposé (branche `feat/t9-marche-et-risques`), à confirmer par le porteur
- **Référence** : demande du porteur (courbe des taux, adjudications, marché secondaire, risque
  de contrepartie, risque de créance), ticket T9

## Contexte

Les courbes de taux et les adjudications de la CEMAC sont publiques : les inventer serait
inutile et trompeur. Les engagements d'une banque, eux, sont confidentiels : la démonstration
ne peut en montrer que des fictifs. Les deux natures se côtoient donc pour la première fois.

## Décision

1. **Deux dossiers, jamais mélangés.** Le réel est lu dans `data/reference/marche/`, le fictif
   dans `data/synthetic/`. La classification du catalogue (`publique` ou `synthetique`) décide
   du dossier.
2. **Deux contrats opposés.** Une ligne de marché doit porter `is_synthetic = false`, une
   source, un lien `https` et une date de relevé. Une ligne d'engagement doit porter
   `is_synthetic = true`. Une ligne qui se trompe de nature bloque la publication.
3. **Un chiffre absent reste absent.** Il s'affiche « n. p. », jamais zéro.
4. **Quatre jeux de données** : `market_observation`, `market_auction`,
   `treasury_counterparty`, `treasury_exposure` (migration 0006).
5. **Deux lectures d'API** : `GET /market/overview` et `GET /risk/exposures`. `ScenarioInput` et
   `ScenarioResult` restent inchangés.
6. **Aucune note de risque.** Le rapport mesure des montants, des retards et des limites. Il
   n'estime aucune probabilité de défaut.
7. **Les taux réels n'alimentent pas le moteur de placement**, qui garde ses titres `DEMO`.

> **Mis à jour par l'ADR 0006** : les limites par contrepartie et les classes de créances suivent
> désormais les textes COBAC.

## Conséquences

- L'écran dit sur chaque page si ses données sont réelles ou fictives.
- Le relevé est fait à la main : les chiffres ne se mettent pas à jour seuls. Une collecte
  automatique suppose l'accord des sites sources.

## Limites connues

- Les courbes publiées les plus récentes trouvées datent de juillet 2026.
- Les statistiques de septembre 2026 viennent de la presse et du Trésor français, qui citent la
  BEAC : le document d'origine n'a pas pu être ouvert. À recouper.
- Le seuil d'alerte (80 % de la limite), les limites et la borne de 90 jours sont des
  HYPOTHESE_DEMO, `A_VALIDER_METIER`. Ils ne sont pas présentés comme des règles COBAC.
- Un remboursement de crédit attendu n'est pas relié à son débiteur : le test sans
  remboursement les retire donc tous à la fois.
