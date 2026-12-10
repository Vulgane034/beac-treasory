# Spécification fonctionnelle — SENTINEL TREASURY & ALM

- **Version** : 1.0 (alignée sur le document de cadrage du 4 décembre 2026)
- **Statut** : Base de cadrage pour démonstrateur J10 et MVP J45

## 1. Proposition de valeur

> « SENTINEL TREASURY aide à anticiper la position de liquidité, comparer des options de placement et mesurer leur impact sur les besoins futurs, avec des hypothèses explicites et une piste d'audit. »

## 2. Acteurs et rôles (RBAC)

| Acteur | Rôle technique | Responsabilités |
|---|---|---|
| Administrateur | `admin` | Comptes, rôles, paramètres, journaux |
| Analyste trésorerie | `analyst` | Importer, contrôler, consulter, simuler, préparer une fiche |
| Responsable / valideur | `validator` | Examiner, commenter, valider ou rejeter une fiche |
| Auditeur / lecteur | `auditor` | Consulter les éléments autorisés et l'audit |
| Assistant IA | `assistant_ro` | Répondre depuis documents autorisés avec citations, **sans droit de validation** |

## 3. Parcours principal (flux de démonstration)

1. Sélection du jeu de données (synthétique en démo) et de la période (`as_of_date`).
2. Consultation du rapport de qualité des données (complétude, doublons, types, dates, unités).
3. Consultation de la position de liquidité et du calendrier des échéances.
4. Création d'un scénario de placement (`ScenarioInput` — ex. BTA/OTA 2, 3 ou 4 Md FCFA).
5. Recalcul déterministe des rendements nets et de la liquidité résiduelle par horizon (`ScenarioResult`).
6. Comparaison avec le scénario de référence (« Sans placement ») et contrôle des contraintes.
7. Génération d'une fiche de décision explicable (`DecisionBrief`) avec hypothèses et limites.
8. Validation, rejet ou commentaire par un responsable avec journalisation horodatée.

## 4. Exigences fonctionnelles (F01–F12)

| ID | Fonction | Priorité / Jalon | Critère d'acceptation |
|---|---|---|---|
| **F01** | Import CSV/XLSX | Démo (J3–J5) | Import validé ou rejeté avec rapport d'erreurs structuré |
| **F02** | Qualité des données | Démo (J3–J5) | Contrôles schéma, types, doublons, dates, nulls, unités |
| **F03** | Position de liquidité | Démo (J3–J5) | Totaux, flux entrants/sortants, échéances, période |
| **F04** | Prévision J+1/J+7/J+30 | MVP (J26–J32) | Baseline + backtest chronologique (MAE, WAPE, biais) documentés |
| **F05** | Scénarios de placement | Démo (J6–J8) | Montant, instrument BTA/OTA, taux/prix, échéance, hypothèses |
| **F06** | Calcul financier | Démo (J3–J5) | Calculs déterministes couverts par cas de référence indépendants |
| **F07** | Comparaison | Démo (J6–J8) | Comparatif rendement, échéances et liquidité résiduelle |
| **F08** | Contraintes | MVP (J26–J32) | Seuils validés par le métier ; dépassements explicitement signalés |
| **F09** | Fiche de décision | Démo (J6–J8) | Données, hypothèses, calculs, limites, date, statut, valideur |
| **F10** | Audit | MVP (J33–J38) | Traçabilité utilisateur, action, horodatage, objet, version |
| **F11** | RBAC | MVP (J33–J38) | Accès refusé par défaut ; tests d'autorisation par rôle |
| **F12** | RAG | Optionnel (différé) | Réponses sourcées et filtrées par rôle, uniquement si corpus autorisé |

## 5. Règles provisoires à valider avec le métier

- La liquidité projetée n'est pas nécessairement immédiatement mobilisable.
- Tout placement doit être évalué avec ses échéances et les besoins intermédiaires.
- Le rendement brut ne suffit pas : coûts, financement et risques sont à intégrer.
- Ne jamais inventer de limites internes ni de ratios réglementaires COBAC.
- Aucune recommandation n'est un ordre ou une décision autonome.

## 6. Plan MVP — 45 jours ouvrés

- **J1–J2** : Cadrage, parcours, données, architecture, critères → spécification, backlog, dataset synthétique.
- **J3–J5** : Data Hub minimal, position, calculs → import, contrôles, moteur testé.
- **J6–J8** : Cockpit, courbe, scénarios, fiche → démo bout en bout.
- **J9–J10** : Tests, corrections, répétition → **Démo V0.1 présentable**.
- **J11–J17** : Data Hub renforcé, historique, provenance → Data Hub MVP.
- **J18–J25** : Moteur financier, conventions, cas de référence → Investment Engine revu.
- **J26–J32** : Prévisions, baselines, stress, contraintes → Liquidity Engine évalué.
- **J33–J38** : API, RBAC, audit, interface intégrée → Application intégrée.
- **J39–J43** : Tests système, sécurité, documentation → Rapport QA et guides.
- **J44–J45** : Package et démonstration complète → **MVP V1.0 et proposition de pilote**.
