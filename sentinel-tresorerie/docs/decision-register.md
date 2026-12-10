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
| Mise en production bancaire | Hors périmètre | Projet distinct hors démo J10 et MVP J45 |
| Stack API FastAPI + Pydantic + OpenAPI | Retenu (ADR 0001) | Remplace le squelette Express initial ; calculs isolés en Python |
