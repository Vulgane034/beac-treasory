# Glossaire — SENTINEL TREASURY & ALM

## Instruments et marché CEMAC (MSVT)

- **BTA (Bon du Trésor Assimilable)** : titre de créance à court terme émis par un Trésor national CEMAC (maturités standards : 13, 26 et 52 semaines ; valeur nominale usuelle 1 000 000 FCFA).
- **OTA (Obligation du Trésor Assimilable)** : titre de créance à moyen/long terme émis par un Trésor national CEMAC (maturités standards : 2 à 10 ans ; valeur nominale usuelle 10 000 FCFA).
- **SVT (Spécialiste en Valeurs du Trésor)** : établissement agréé participant au marché primaire des valeurs du Trésor.
- **BEAC** : Banque des États de l'Afrique Centrale.
- **COBAC** : Commission Bancaire de l'Afrique Centrale (cadre prudentiel applicable aux banques CEMAC).
- **TIAO** : Taux d'Intérêt des Appels d'Offres (taux directeur principal de la BEAC).
- **CEMAC** : Communauté Économique et Monétaire de l'Afrique Centrale (`CM`, `GA`, `CG`, `TD`, `CF`, `GQ`).
- **CCA** : selon le contexte, **CCA Bank** (établissement bancaire) ou **Caisse Congolaise d'Amortissement** — toujours lever l'ambiguïté explicitement.

## Trésorerie, liquidité et ALM

- **Position de liquidité (`CashPosition`)** : encours de liquidité disponible constaté à une date d'arrêté (`as_of_date`).
- **Flux prévisionnels (`CashFlow`)** : encaissements et décaissements attendus sur l'horizon de gestion.
- **Cash-flow ladder / Échéancier** : ventilation chronologique des flux contractuels et comportementaux par bucket ou date.
- **Marge théorique** : excédent indicatif `liquidité disponible - besoins estimés sur l'horizon`, avant prise en compte des flux intermédiaires, coûts et réserves obligatoires.
- **Liquidité résiduelle** : liquidité théorique restante après exécution simulée d'un scénario de placement.
- **Rendement brut vs rendement net** : le rendement net tient compte des frais, coûts de financement éventuels et conventions de calcul validées par un spécialiste.
- **Stress test** : simulation de choc de liquidité ou de décalage de flux (sorties accélérées, retards d'encaissement, tension de refinancement).
- **Backtesting chronologique** : évaluation hors-échantillon stricte respectant l'ordre temporel (aucune fuite de données futures), mesurée via `MAE`, `RMSE`, `WAPE` et `biais`.

## Gouvernance des données et développement

- **Donnée synthétique (`HYPOTHESE_DEMO`)** : donnée générée de façon reproductible pour la démonstration ; jamais confondue avec une position réelle.
- **Décision assistée** : recommandation ou comparaison produite par calculs déterministes et présentée avec ses hypothèses, soumise à validation humaine (`DecisionBrief`).
- **ADR (Architecture Decision Record)** : fiche courte datée actant un choix technique ou architectural structurant.
