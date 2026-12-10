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

## 2. Checklist avant merge (Orchestrateur / QA)

- [ ] La tâche correspond à une branche/worktree isolée depuis `develop` (pas de commit direct sur `main`).
- [ ] Aucune donnée confidentielle, donnée interne CCA ou secret n'apparaît dans le diff.
- [ ] Toute hypothèse non validée par le métier est explicitement taguée (`HYPOTHESE_DEMO` / `A_VALIDER_METIER`).
- [ ] Les formules financières / projections ont des tests sur cas limites (taux nul, pair, dates limites, flux nuls/négatifs).
- [ ] Les contrats `ScenarioInput` / `ScenarioResult` et `schemas/` sont synchronisés.
- [ ] `black`, `ruff`, `mypy`, `pytest` et `frontend` (`lint`, `test`, `build`) passent après la dernière modification.
- [ ] `CHANGELOG.md` et la documentation impactée sont à jour.
