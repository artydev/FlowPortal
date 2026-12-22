# 08.04 · Types interdits dans une branche

Étape : [08 · Étape parallel](../README.md) · statut : à faire

## Objectif

`--check` refuse dans une branche les types qui attendent un humain ou CSAgent, et l'imbrication de `parallel`.

## Travail

1. Erreur pour `human_approval`, `user_input`, `agent`, `route`, `parallel`, `workflow` dans `branches` (message : « branche a : type X interdit »).
2. Erreur si `branches` est vide ou n'est pas un dictionnaire.
3. Contrôler les clés de chaque branche avec les règles du type concerné.

## Tests intermédiaires

Fichier : [`test_08_04_interdits.py`](test_08_04_interdits.py) (3 tests).

| Test | Vérifie |
| --- | --- |
| `Interdits.test_valide` | des branches autorisées ne donnent pas d'erreur |
| `Interdits.test_types_interdits` | human_approval, user_input, agent et parallel sont refusés |
| `Interdits.test_branches_vides` | branches vide est une erreur |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 08-etape-parallele/04-interdits
```

## Fini quand

- [ ] tests verts
- [ ] documentation régénérée
