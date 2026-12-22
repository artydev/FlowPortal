# 03.02 · Cycles et limites

Étape : [03 · Vue graphe dans le portail](../README.md) · statut : fait

## Objectif

Le graphe liste ses cycles et expose `max_visits` sur les nœuds, pour les mettre en évidence.

## Travail

1. Réutiliser la détection de cycles de 01.05 (composantes fortement connexes).
2. `cycles` = liste de listes d'ids, dans l'ordre du YAML.
3. Chaque nœud porte `max_visits` (ou `None`).

## Tests intermédiaires

Fichier : [`test_03_02_cycles.py`](test_03_02_cycles.py) (3 tests).

| Test | Vérifie |
| --- | --- |
| `Cycles.test_cycle_detecte` | la boucle tester / corriger est un cycle |
| `Cycles.test_pas_de_cycle` | un workflow sans boucle n'a pas de cycle |
| `Cycles.test_max_visits_expose` | max_visits est porté par le nœud |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 03-vue-graphe/02-cycles
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-22)

- `cycles` vient de `schema.cycles()`, écrit en 01.05 : aucun second calcul.
- Une étape qui boucle sur elle-même est aussi un cycle ; deux boucles séparées donnent deux listes.
- `max_visits` vaut `None` quand l'étape n'a pas de limite.
- 2 tests ajoutés à `tests/test_portal.py` (classe `GraphTests`).
