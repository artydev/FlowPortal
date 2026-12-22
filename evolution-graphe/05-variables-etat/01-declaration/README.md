# 05.01 · Déclaration et valeurs initiales

Étape : [05 · Variables d'état (state: et set:)](../README.md) · statut : à faire

## Objectif

Le bloc `state:` crée `ctx['state']` au démarrage, avec la valeur par défaut de chaque type.

## Travail

1. Ajouter `state` à `TOP_KEYS`.
2. Valeurs initiales : list → [], dict → {}, integer/number → 0, string → "", boolean → false ; `default` les remplace.
3. Interdire une étape d'id `state` (elle écraserait les variables).

## Tests intermédiaires

Fichier : [`test_05_01_declaration.py`](test_05_01_declaration.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `Declaration.test_valeurs_initiales` | chaque variable reçoit sa valeur initiale |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 05-variables-etat/01-declaration
```

## Fini quand

- [ ] tests verts
