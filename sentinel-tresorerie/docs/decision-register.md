# Registre des décisions — SENTINEL TREASURY & ALM

Référence : Document de cadrage v1.0 (4 décembre 2026), §15.

| Élément | Statut | Action / Décision |
|---|---|---|
| Architecture cinq blocs + socle | Retenu | Conserver et implémenter dans `backend/app/` |
| Optimiseur / simulateur de placement sous contrainte de liquidité | Hypothèse démo | Tester la proposition avec la Direction de Trésorerie |
| Données synthétiques | Retenu | Créer un dataset reproductible et documenté (`data/synthetic/`) |
| Prévisions `J+1` / `J+7` / `J+30` | Proposition | Valider utilité, granularité et données disponibles |
| Catalogue BTA/OTA | Proposition | Valider instruments, frais, financement et conventions avec un spécialiste |
| Assistant RAG | Optionnel petite version | Différer tant qu'aucun corpus autorisé n'est fourni |
| Données internes CCA | Non disponibles / non autorisées | Ne jamais utiliser sans accord écrit et environnement contrôlé |
| Limites de liquidité & ratios COBAC | Inconnues | À valider avec le métier et la conformité ; ne pas inventer |
| Mise en production bancaire réelle (données/infra CCA) | Hors périmètre, gated | Toujours soumis aux conditions §13 (sponsor, données autorisées, sécurité/conformité validées) ; reste un projet distinct — voir ADR 0003 pour ce qui est clarifié ci-dessous |
| Rigueur d'ingénierie « production-grade » (environnements, CI/CD, images Docker versionnées, rollback) | Retenu (ADR 0003) | Construite dès la démo J10 — ne préjuge pas de la décision de mise en production réelle, qui reste gated (ligne ci-dessus) |
| Stack API FastAPI + Pydantic + OpenAPI | Retenu (ADR 0001) | Remplace le squelette Express initial ; calculs isolés en Python |
| Datalake médaillon (bronze/silver/gold) pour le Data Hub | Retenu (ADR 0002) | Batch-first ; interface streaming documentée mais non activée tant qu'aucune source temps réel n'est validée avec le métier |
| Rôle technique interne `data_engineer` (accès bronze/silver) | Retenu (ADR 0002) | Distinct des rôles métier ; jamais exposé par l'API `/api/v1/*` |
| Registre d'images Docker et infrastructure de production cible | Inconnues | À valider avec la DSI CCA (M. Kouameko) — non traité par ADR 0003 |
| Règle d'alerte de liquidité de la démo : point bas de l'horizon ≥ seuil minimal paramétrable | Hypothèse démo (accord du porteur, 2026-12-28) | Remplace la comparaison aux besoins cumulés, qui les comptait deux fois ; seuil fictif de 500 M FCFA à valider avec la Trésorerie |
| Vision groupe : quatre banques fictives, chacune jugée seule | Proposition (ADR 0004, 2026-12-30) | À confirmer : liste des entités suivies, transferts possibles, seuil par banque |
| Conventions BTA/OTA de la démo : BTA à intérêts précomptés ACT/360, OTA à coupon annuel, frais payés à l'entrée | Hypothèse démo (accord du porteur, 2026-12-28) | Source : documents BEAC pour le Cameroun, 2020 ; règles en vigueur et autres pays à valider avec un spécialiste |
| Test de résistance de la démo : encaissements clients réduits de 5, 10 et 20 % | Hypothèse démo (accord du porteur, 2026-12-28) | Ampleur des chocs à valider avec la Trésorerie |
| Données de marché réelles (BEAC et presse), séparées des données fictives | Proposition (ADR 0005, 2026-12-30) | Relevé manuel ; chiffres de septembre 2026 à recouper avec le document BEAC |
| Limites par contrepartie, alerte à 80 %, créances suivies au-delà de 90 jours | Remplacé (ADR 0006, 2026-12-30) | Plafonds inventés, abandonnés au profit des textes COBAC |
| Normes COBAC et BEAC écrites dans un seul fichier, jugées par banque | Proposition (ADR 0006, 2026-12-30) | À confirmer par la conformité : texte de R-2010/02, traitement des États, assiette des réserves, pondérations 2026 |
