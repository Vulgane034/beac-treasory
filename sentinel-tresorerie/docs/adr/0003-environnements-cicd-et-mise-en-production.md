# ADR 0003 — Environnements, pipeline CI/CD et trajectoire vers la mise en production

- **Date** : 2026-12-11
- **Statut** : Accepté
- **Référence** : document de cadrage v1.0 §9 (environnements dev/test/demo), §13
  (conditions de passage à un pilote), `docs/decision-register.md` (« Mise en
  production : Hors périmètre »), demande explicite : traiter le développement
  comme un véritable projet d'entreprise, jusqu'à la mise en production.

## Contexte

Le cadrage initial prévoit 3 environnements (`dev`/`test`/`demo`) et classe
explicitement la **mise en production bancaire** comme hors périmètre du
démonstrateur J10 et du MVP J45 (« Production | Hors périmètre | Projet
distinct »). Il a été demandé de conduire le développement « comme sur un vrai
projet d'entreprise, avec mise en production ».

**Ces deux points ne sont pas contradictoires** s'ils sont distingués
clairement :

1. **La rigueur d'ingénierie** (environnements, CI/CD, versionnement, images
   Docker, observabilité, réversibilité) doit être **production-grade dès
   maintenant** — ce n'est pas réservé à un hypothétique « jour où on sera en
   prod ».
2. **Le déclenchement réel d'une mise en production chez CCA Bank** (données
   réelles, infrastructure CCA, DSI, conformité COBAC) reste **gouverné par les
   conditions déjà validées** (cadrage §13 : sponsor identifié, périmètre et
   données autorisés, sécurité/conformité approuvées, baseline et critères de
   succès convenus) — ADR 0003 ne lève pas cette barrière, il construit le
   chemin qui permettra de la franchir **quand** les conditions seront remplies.

## Décision

### 1. Quatre environnements, pas trois

| Environnement | Objet | Données | Déploiement |
|---|---|---|---|
| **dev** | Poste de chaque agent/développeur | Synthétiques locales | Manuel, `docker compose up` |
| **test** | Exécution CI (`.github/workflows/ci.yml`) | Synthétiques, jetables | Automatique, à chaque PR |
| **demo** | Démonstration interne / devant la Trésorerie CCA (J10, puis pilote) | Synthétiques exclusivement (`SENTINEL_SYNTHETIC_ONLY=true`) | Automatique depuis `develop`, à la demande |
| **staging** *(nouveau)* | Répétition générale dans des conditions proches de la cible de production (mêmes images Docker, même pipeline de migration) | Synthétiques ou données internes **uniquement si accord écrit** (cadrage §9 règle de minimisation) | Automatique depuis `main`, à la demande |
| **production** *(gated)* | Usage réel par la Trésorerie CCA | Données réelles CCA | **Manuel, approuvé, uniquement si les conditions du cadrage §13 sont réunies** — jamais automatique |

`staging` est l'environnement qui rend la trajectoire vers la production
*réelle* sans la déclencher : mêmes artefacts (images Docker versionnées), même
procédure de migration, mêmes contrôles — seule la bascule finale vers
l'infrastructure et les données de CCA est un acte humain et métier distinct.

### 2. Images Docker versionnées (nouveau)

- `backend/Dockerfile` : image API FastAPI minimale (`requirements-api.txt`,
  dépendances runtime uniquement — jamais `pandas`/`pandera`/etc. dans cette
  image).
- `pipeline/Dockerfile` : image batch/ETL (datalake médaillon ADR 0002 + pipeline
  BMS historique), dépendances analytiques complètes (`requirements.txt`).
- `frontend/Dockerfile` : build Vite multi-stage → Nginx (SPA + reverse proxy
  `/api` vers le backend).
- `docker-compose.yml` étendu avec les services `backend` et `frontend` (en plus
  de `postgres`, et `chromadb`/`ollama` sous le profil `phase3` existant) —
  `docker compose up` démarre désormais la pile applicative complète, pas
  seulement l'infrastructure.
- Toute image est taguée par version sémantique (`IMAGE_TAG`, cf. §3) —
  jamais `latest` en dehors de `dev`.

### 3. Versionnement et branches

- **Branches** : `develop` (intégration continue des tickets, cf. AGENTS.md §4)
  → `main` (releases). Jamais de commit direct sur `main`.
- **Versionnement sémantique** (`MAJOR.MINOR.PATCH`), aligné sur
  `calculation_version`/`contracts_version` déjà présents dans
  `backend/app/core/config.py` — toute release tague `main` (`vX.Y.Z`) et met à
  jour `CHANGELOG.md` (déjà au format Keep a Changelog).
- Un tag `vX.Y.Z` déclenche la construction et le tag des 3 images Docker avec
  la même version (`IMAGE_TAG=X.Y.Z`), garantissant qu'une version du logiciel
  correspond à un jeu d'images identifié de façon unique et reproductible.

### 4. CI/CD

- **CI** (déjà en place, `.github/workflows/ci.yml`) : lint/type/test Python et
  frontend sur chaque PR — inchangé.
- **CD** (nouveau, ce ADR) : job `build-images` qui construit les 3 images
  Docker sur chaque push `develop`/`main` et sur chaque tag, sans les publier
  tant qu'aucun registre d'images n'est désigné par la DSI CCA (point ouvert,
  cf. §5 Conséquences). Déploiement vers `demo`/`staging` : automatique depuis
  l'image construite, dans un environnement contrôlé par l'équipe projet.
  Déploiement vers `production` : **toujours un acte manuel et approuvé**,
  jamais une conséquence automatique d'un tag ou d'un merge.

### 5. Réversibilité (rollback)

- **Base de données** : toute migration Alembic doit fournir une fonction
  `downgrade()` réelle et testée (déjà la convention adoptée pour
  `migrations/versions/0001_initial.py`) — pas de migration à sens unique sans
  justification explicite consignée.
- **Application** : rollback = redéploiement du tag d'image précédent
  (`IMAGE_TAG`) ; aucune mise à jour applicative n'est faite « en place » sans
  version antérieure identifiable.
- **Données** : cohérent avec le lignage du datalake (ADR 0002) — une
  anomalie détectée en gold peut être tracée jusqu'à son lot bronze d'origine.

### 6. Observabilité minimale avant toute promotion vers `staging`

- `/health` existe déjà (statut, version, environnement, `synthetic_only`).
- Journalisation structurée déjà en place (`structlog` côté Python, `pino`
  prévu côté Node historique — le frontend actuel n'a pas de backend Node).
- Avant toute promotion `staging`→(future décision)`production`, un minimum de
  métriques (taux d'erreur, latence `/api/v1/scenarios/simulate`,
  disponibilité) doit être défini — explicitement un point **À_VALIDER_METIER**
  avec la DSI CCA (M. Kouameko), pas une décision à prendre seul ici.

## Conséquences

- **Positives** : le projet se construit, dès la démo J10, avec les pratiques
  (images versionnées, CI/CD, rollback, environnements étagés) qui permettront
  une vraie mise en production sans tout refaire — « production-ready
  l'ingénierie, production-gated le déploiement ».
- **Points d'attention / décisions encore ouvertes** (à ne pas trancher seul,
  à remonter à l'orchestrateur humain / au métier) :
  - Aucun registre d'images Docker n'est encore désigné (dépôt interne CCA,
    registre cloud, ou autre) — le CD construit les images mais ne les publie
    nulle part tant que ce choix n'est pas fait avec la DSI.
  - Aucune infrastructure cible de production n'est connue (serveurs CCA,
    cloud, Kubernetes ou VM) — relève du « Dossier technique pour
    M. Kouameko » déjà prévu, pas de cet ADR.
  - `staging` avec des données internes CCA reste soumis à la même règle de
    minimisation et d'accord écrit que toute donnée réelle (AGENTS.md §2.4) —
    en pratique, `staging` tournera sur données synthétiques tant qu'aucun
    accord n'est signé.
  - Le registre des décisions (`docs/decision-register.md`) est mis à jour
    pour refléter cette clarification, sans supprimer la barrière déjà actée
    sur la mise en production réelle.
