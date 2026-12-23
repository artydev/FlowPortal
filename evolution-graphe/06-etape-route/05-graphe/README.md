# 06.05 · Arêtes route dans la vue graphe

Étape : [06 · Étape route : le LLM choisit parmi des branches déclarées](../README.md) · statut : fait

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

- [x] tests verts

## Réalisation (2026-12-22)

- `schema.aretes()` : une arête `route` par choix, libellée par sa description, plus une arête « par défaut » si `default`
  n'est pas l'un des choix. `Portal.graph` dessine l'étape en décision (hexagone).
- L'historique garde le choix et la raison de chaque passage (`routes`, 50 au plus). La raison s'affiche au survol de la
  flèche suivie, et en clair dans le détail de l'étape (portail et chat).
- Les arêtes servent aussi au calcul des boucles : `--check` signale une `route` dans une boucle sans limite, comme un
  `agent`. L'étiquette « CSAgent » des cartes et `uses_agent` du mode MCP tiennent compte de `route`.
- L'interface classique (`ui/index.html`) dessine aussi les branches et écrit la raison dans ses événements.
- 4 tests Python (classe `GrapheTests`) et 1 test JavaScript ajoutés. Rendu vérifié dans Chromium avec un faux CSAgent.
