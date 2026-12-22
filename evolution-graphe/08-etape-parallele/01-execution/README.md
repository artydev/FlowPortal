# 08.01 · Exécution des branches et résultats

Étape : [08 · Étape parallel](../README.md) · statut : à faire

## Objectif

L'étape `parallel` exécute chaque branche et range les résultats dans `ctx[id][branche]`.

## Travail

1. Extraire de `_run()` la préparation des paramètres (`resolve_all`, cas `transform`, rappels internes) dans `_params(step)`.
2. Exécuter chaque branche avec `REGISTRY[type](params)`.
3. Résultat : `{<branche>: <résultat>, output: résumé, status}`.

## Tests intermédiaires

Fichier : [`test_08_01_execution.py`](test_08_01_execution.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `Execution.test_resultats_par_branche` | chaque branche a son résultat sous l'id de l'étape |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 08-etape-parallele/01-execution
```

## Fini quand

- [ ] tests verts
