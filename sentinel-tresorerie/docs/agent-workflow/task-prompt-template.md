# Modèle de prompt de tâche agentique et checklist de revue

Référence : Document de cadrage v1.0, Sections 8 et 9.2–9.3.

## 1. Gabarit de prompt standard (§9.2)

```text
RÔLE : [Orchestrateur | Data Engineer | Quant/Treasury | Backend | Frontend | QA/Security | Documentation]
CONTEXTE : Lire AGENTS.md, docs/functional-spec.md, docs/api-contracts.md et le dictionnaire de données.
OBJECTIF UNIQUE : [Résultat précis et vérifiable attendu, lié à Fx et Jx-Jy]
PÉRIMÈTRE AUTORISÉ : [Liste explicite des fichiers/dossiers modifiables]
HORS PÉRIMÈTRE : [Ce qui ne doit pas être touché ni inventé]
CONTRATS : [Schémas Pydantic/OpenAPI, unités FCFA / jours / %, conventions applicables]
ACCEPTATION : [Critères objectifs de réussite]
TESTS : [Tests unitaires, contrats, intégration ou cas de référence exigés]
PROCÉDURE :
1. Proposer un plan court avant d'éditer.
2. Implémenter dans le périmètre autorisé.
3. Exécuter les vérifications et tests.
4. Signaler explicitement toute hypothèse provisoire ou limite.
LIVRABLE : Résumé des changements, fichiers modifiés, commandes exécutées et résultats observés, risques restants.
RAPPEL : Ne pas inventer de règle financière ni modifier un contrat sans accord explicite.
```

## 2. Cycle ticket et boucle de revue (AGENTS.md §4)

Tout ticket passe par : `À faire → En cours (implémentation) → En revue
(Reviewer) → Validé | Rejeté (retour en cours)`. Le Reviewer d'un ticket n'est
**jamais** l'agent/contexte qui l'a implémenté. Un rejet n'est jamais définitif :
il renvoie le ticket chez l'implémenteur avec un motif précis, et on reboucle
jusqu'à validation réelle (garde-fou : signalement à l'orchestrateur au-delà de
3 boucles sur le même ticket).

## 3. Gabarit de revue (Reviewer)

Le Reviewer reçoit le prompt de tâche d'origine (§1) tel qu'exécuté, le diff
produit, et **ré-exécute lui-même** — il ne reformule jamais la parole de
l'implémenteur en vérité :

```text
RÔLE : Reviewer (ticket [ID], ex. T1.2)
CONTEXTE : Lire AGENTS.md §2 et §4, le prompt de tâche d'origine du ticket [ID]
(section ACCEPTATION, TESTS, PÉRIMÈTRE AUTORISÉ), le diff produit par
l'implémenteur.
OBJECTIF UNIQUE : Rendre un verdict Validé/Rejeté sur le ticket [ID], fondé
uniquement sur une vérification indépendante, jamais sur le résumé de
l'implémenteur.
PROCÉDURE :
1. Lire le diff en entier ; vérifier qu'aucun fichier hors PÉRIMÈTRE AUTORISÉ
   n'a été modifié.
2. Ré-exécuter soi-même, dans un environnement propre, toutes les commandes de
   TESTS listées par le ticket (jamais se fier à "les tests passent" affirmé par
   l'implémenteur) : `black --check`, `ruff check`, `mypy`, `pytest` et/ou
   `npm run lint && npm test && npm run build` selon le périmètre.
3. Vérifier chaque critère d'ACCEPTATION un par un, explicitement.
4. Vérifier l'absence d'invention financière/réglementaire non taguée
   (AGENTS.md règle 1) : toute convention provisoire doit porter
   `HYPOTHESE_DEMO` / `A_VALIDER_METIER`.
5. Vérifier l'absence de donnée confidentielle, donnée interne CCA ou secret
   dans le diff.
6. Vérifier que les contrats `ScenarioInput`/`ScenarioResult`/`schemas/` ne sont
   pas modifiés sans ADR.
7. Vérifier que `CHANGELOG.md` et la documentation impactée sont à jour (sinon,
   le signaler explicitement comme condition du verdict).
VERDICT (obligatoire, l'un des deux, jamais un entre-deux) :
- **Validé** — chaque critère ci-dessus est vérifié positivement ; le ticket
  peut être coché dans le backlog et mergé.
- **Rejeté** — lister précisément : quel critère ACCEPTATION/TESTS échoue, quel
  fichier est hors périmètre, ou quelle règle est violée ; le ticket retourne à
  l'implémenteur sur ce(s) point(s) uniquement (pas de nouvelle revue complète
  si le reste était déjà validé).
LIVRABLE : Verdict + liste des vérifications effectuées + sortie réelle des
commandes ré-exécutées (pas un résumé) +, si Rejeté, le motif précis renvoyé à
l'implémenteur.
```

### Checklist de revue (reprise par le Reviewer avant tout verdict `Validé`)

- [ ] La tâche correspond à une branche/worktree isolée depuis `develop` (pas de commit direct sur `main`).
- [ ] Aucune donnée confidentielle, donnée interne CCA ou secret n'apparaît dans le diff.
- [ ] Toute hypothèse non validée par le métier est explicitement taguée (`HYPOTHESE_DEMO` / `A_VALIDER_METIER`).
- [ ] Les formules financières / projections ont des tests sur cas limites (taux nul, pair, dates limites, flux nuls/négatifs).
- [ ] Les contrats `ScenarioInput` / `ScenarioResult` et `schemas/` sont synchronisés.
- [ ] `black`, `ruff`, `mypy`, `pytest` et `frontend` (`lint`, `test`, `build`) ré-exécutés **par le Reviewer lui-même** et passent après la dernière modification.
- [ ] `CHANGELOG.md` et la documentation impactée sont à jour.
- [ ] Aucun fichier hors `PÉRIMÈTRE AUTORISÉ` du ticket n'a été touché.
