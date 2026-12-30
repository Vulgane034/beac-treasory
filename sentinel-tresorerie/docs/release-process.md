# Process de release — SENTINEL TREASURY & ALM

Référence : ADR 0003 (`docs/adr/0003-environnements-cicd-et-mise-en-production.md`).

## 1. Branches

- `develop` : intégration des tickets validés (cf. `AGENTS.md` §4 — jamais un
  ticket non `Validé` par son Reviewer).
- `main` : releases uniquement, via merge depuis `develop`. Jamais de commit
  direct.
- Pas de commit direct sur `main` ni `develop` hors fusion de ticket validé.

## 2. Versionnement

- Semver (`MAJOR.MINOR.PATCH`) sur `main`, taggé `vX.Y.Z`.
- `MAJOR` : changement de contrat `ScenarioInput`/`ScenarioResult` (toujours
  avec ADR, cf. `docs/api-contracts.md` §3).
- `MINOR` : nouvelle fonctionnalité (ex. un lot du backlog livré).
- `PATCH` : correction sans changement de contrat.
- `backend/app/core/config.py` (`app_version`, `contracts_version`,
  `calculation_version`) est mis à jour en cohérence avec le tag de release.

## 3. Étapes d'une release

1. Tous les tickets visés sont `Validé` (AGENTS.md §4) et fusionnés sur `develop`.
2. PR `develop` → `main`, revue par l'orchestrateur humain.
3. Tag `vX.Y.Z` sur `main`.
4. CD construit et tague les 3 images (`sentinel-backend`, `sentinel-pipeline`,
   `sentinel-frontend`) avec `IMAGE_TAG=X.Y.Z`.
5. Déploiement automatique vers `demo` (et `staging` si applicable) avec ces
   images taguées.
6. `CHANGELOG.md` : la section `[Non publié]` devient `[X.Y.Z] - <date>`.
7. **Déploiement vers `production` : jamais à cette étape** — nécessite une
   décision humaine distincte, conditionnée par le cadrage §13.

## 4. Rollback

- **Application** : redéployer le tag d'image `IMAGE_TAG` précédent. Aucune
  modification « en place » d'un conteneur en cours d'exécution.
- **Base de données** : `alembic downgrade -1` (ou vers la révision cible) —
  chaque migration doit avoir un `downgrade()` testé avant d'être taguée dans
  une release.
- **Données (datalake)** : un lot gold suspect peut être reconstruit depuis
  silver (ADR 0002) ; un lot silver suspect peut être revalidé depuis bronze
  (immuable) — jamais besoin de « restaurer » une sauvegarde pour revenir en
  arrière sur une transformation.

## 5. Ce qui N'EST PAS couvert ici (décisions ouvertes, non prises seul)

- Registre d'images Docker cible (dépôt CCA, cloud, autre).
- Infrastructure de production réelle (relève du dossier technique DSI,
  M. Kouameko).
- Déclenchement effectif d'une mise en production (cadrage §13 — sponsor,
  données autorisées, sécurité/conformité validées).
