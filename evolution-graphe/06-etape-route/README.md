# 06 · Étape route : le LLM choisit parmi des branches déclarées

Référence : **P8** du document « FlowPortal : évolutions vers un moteur de graphe d'orchestration LLM » · Phase 2 · composition · statut : fait

## Objectif

Un routeur piloté par le LLM, sans texte libre : l'étape `route` pose une question à CSAgent, qui ne peut
répondre que par l'un des `choices` déclarés. Toute réponse hors liste mène à `default`. C'est le motif
« routeur » des graphes d'orchestration, en gardant la règle : le LLM ne crée jamais d'arête.

## Dépend de

02 · sortie structurée (validation, extraction, consigne), 03 · vue graphe (arêtes `route`)

## Fichiers touchés

- `nodes/route_node.py` (nouveau)
- `engine.py` (`_next_id` suit le choix)
- `schema.py`
- `portal.py` (`graph`)
- `ui/portal.html` (affichage de la raison)

## Sous-étapes

| # | Sous-étape | Tests | Statut |
| --- | --- | --- | --- |
| 01 | [Le choix du LLM détermine l'étape suivante](01-choix/README.md) | 2 | fait |
| 02 | [Réponse hors liste : branche par défaut](02-hors-liste/README.md) | 2 | fait |
| 03 | [Question envoyée au LLM](03-consigne/README.md) | 1 | fait |
| 04 | [Validation par schema.py](04-schema/README.md) | 4 | fait |
| 05 | [Arêtes route dans la vue graphe](05-graphe/README.md) | 1 | fait |

Lancer tous les tests de l'étape :

```
python evolution-graphe/lancer_tests.py 06-etape-route
```

## Exemples

- [`exemples/tri_demandes.yaml`](exemples/tri_demandes.yaml), version complète dans `workflows/tri_demandes.yaml`

## Définition de « fini »

- [x] les 5 sous-étapes sont terminées
- [x] la suite existante passe toujours (`py -m unittest discover -s tests -p "test_*.py"`)
- [x] un exemple de tri de demandes dans `workflows/`

Bilan : [RAPPORT.md](RAPPORT.md).
