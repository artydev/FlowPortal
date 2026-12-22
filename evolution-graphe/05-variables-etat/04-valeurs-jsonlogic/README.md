# 05.04 · Valeurs calculées par JsonLogic

Étape : [05 · Variables d'état (state: et set:)](../README.md) · statut : à faire

## Objectif

Une valeur de `set:` qui est une règle JsonLogic (dictionnaire avec un opérateur) est évaluée sur `ctx`.

## Travail

1. Distinguer une règle JsonLogic d'un dictionnaire littéral : un seul opérateur connu de `jsonlogic.py` → règle.
2. Évaluer avec `jsonlogic.apply(regle, ctx)`.

## Tests intermédiaires

Fichier : [`test_05_04_valeurs_jsonlogic.py`](test_05_04_valeurs_jsonlogic.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `ValeursJsonLogic.test_regle_evaluee` | une règle JsonLogic est évaluée |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 05-variables-etat/04-valeurs-jsonlogic
```

## Fini quand

- [ ] tests verts
