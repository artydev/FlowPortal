# 05.03 · Règles append, add et merge

Étape : [05 · Variables d'état (state: et set:)](../README.md) · statut : à faire

## Objectif

Les variables s'accumulent au lieu de s'écraser : ajout à une liste, somme, fusion de dictionnaires.

## Travail

1. `append` : ajoute la valeur à la liste.
2. `add` : additionne (integer, number).
3. `merge` : fusionne un dictionnaire (une chaîne JSON est acceptée).

## Tests intermédiaires

Fichier : [`test_05_03_reducteurs.py`](test_05_03_reducteurs.py) (3 tests).

| Test | Vérifie |
| --- | --- |
| `Reducteurs.test_append_dans_une_boucle` | append accumule une valeur par passage |
| `Reducteurs.test_add` | add additionne |
| `Reducteurs.test_merge` | merge fusionne des dictionnaires |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 05-variables-etat/03-reducteurs
```

## Fini quand

- [ ] tests verts
