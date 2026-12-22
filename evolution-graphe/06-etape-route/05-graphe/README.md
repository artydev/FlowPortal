# 06.05 · Arêtes route dans la vue graphe

Étape : [06 · Étape route : le LLM choisit parmi des branches déclarées](../README.md) · statut : à faire

## Objectif

La vue graphe (03) dessine une arête `route` par choix, libellée par sa description ; l'étape est une décision.

## Travail

1. Dans la fonction commune des arêtes (03.01), ajouter les arêtes `route`.
2. `shape: decision` pour le type `route`.
3. Dans l'historique, afficher la raison du choix au survol de l'arête suivie.

## Tests intermédiaires

Fichier : [`test_06_05_graphe.py`](test_06_05_graphe.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `GrapheRoute.test_aretes_route` | une arête route par choix |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 06-etape-route/05-graphe
```

## Fini quand

- [ ] tests verts
