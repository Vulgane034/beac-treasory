# ADR 0006 — Normes COBAC et BEAC, écrites à un seul endroit

- **Date** : 2026-12-30
- **Statut** : Proposé (branche `feat/t10-normes-cobac-beac`), à confirmer par le porteur et la
  conformité
- **Référence** : demande du porteur (« consulte les règles BEAC et COBAC et homogénéise tout »),
  ticket T10. Remplace les limites par contrepartie de l'ADR 0005.

## Contexte

Le lot T9 utilisait des plafonds de groupe inventés et des tranches de retard sans lien avec un
texte. Les règles de la CEMAC raisonnent autrement : par banque, et en part des fonds propres.

## Règles retenues

| Sujet | Règle | Texte | Lecture |
|---|---|---|---|
| Liquidité | Au moins 100 % à un mois, avec les pondérations des articles 2 et 3 | R-93/06 | Texte officiel |
| Transformation | Au moins 50 % à plus de 5 ans | R-93/07, art. 4 | Texte officiel (extrait) |
| Réserves obligatoires | 6,50 % des dépôts à vue, 4,00 % des dépôts à terme | CPM du 29/06/2026, maintenu le 14/12/2026 | Rapport BEAC de septembre 2026 |
| Un même client | 25 % des fonds propres nets depuis le 1er janvier 2023 | R-2010/02 modifié par R-2020/01 | Sites juridiques et presse |
| Grands risques | Au-delà de 10 % des fonds propres ; total de 800 % au plus | idem | Un site juridique, études BEAC |
| Fonds propres | Au moins 10,5 % des risques pondérés | R-2010/01 | Rapport annuel COBAC 2024 |
| Créances | Impayées jusqu'à 90 jours, douteuses au-delà | R-2018/01, art. 6 à 9 | Texte officiel |
| Contagion | Un client douteux l'est pour tous ses crédits | R-2018/01, art. 10 | Texte officiel |
| Provisions | Sans garantie 50 % puis 100 % ; garanties 3 à 5 : 25, 75, 100 % ; garanties 1 et 2 : aucune | R-2018/01, art. 18 | Texte officiel |

## Décision

1. **`backend/app/risk/rules.py` est la seule source** des seuils réglementaires. Chaque règle
   porte son texte, son lien, et dit si le texte officiel a été lu.
2. **Les limites se jugent banque par banque**, sur ses fonds propres. `group_limit` disparaît du
   contrat (migration 0007). Le total du groupe reste une information.
3. **Un État n'a pas de verdict** face à la limite de 25 % : les textes lus ne tranchent pas.
   L'écran affiche « À confirmer ».
4. **Nouveau jeu `treasury_regulatory_balance`** : les postes de bilan nécessaires. Une banque
   exposée sans bilan bloque la publication.
5. **Une norme est jugée sur les montants**, jamais sur le ratio arrondi.
6. **Le seuil interne de trésorerie (500 M) reste distinct des normes** : il pilote le point bas
   des 30 jours, il n'est pas réglementaire. Il est nommé « seuil interne fictif ».

## Limites connues

- Le rapport de liquidité ne prend que les postes présents dans le jeu. Manquent notamment les
  comptes de recouvrement, les comptes de régularisation et les accords de refinancement.
- La trésorerie disponible sert de « solde de trésorerie » : A_VALIDER_METIER.
- L'épargne est comptée avec les dépôts à vue pour les réserves : A_VALIDER_METIER.
- La première clôture annuelle après le déclassement compte pour la première année de
  provision : A_VALIDER_METIER.
- Non traités : créances sensibles, provision générale, créances immobilisées sur l'État,
  délai de 180 jours des crédits immobiliers, réduction accordée aux entreprises de « grand
  standing », engagements sur apparentés, couverture des immobilisations.
- Les alertes avant la limite (80 % d'un maximum, 120 % d'un minimum) sont internes :
  HYPOTHESE_DEMO.
