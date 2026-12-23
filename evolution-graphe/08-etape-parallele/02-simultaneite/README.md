# 08.02 · Exécution réellement simultanée

Étape : [08 · Étape parallel](../README.md) · statut : fait

## Objectif

Deux branches de 0,8 s chacune durent environ 0,8 s au total, pas 1,6 s.

## Travail

1. Utiliser `concurrent.futures.ThreadPoolExecutor(max_workers=…)` (défaut : nombre de branches, plafonné à 4).

## Tests intermédiaires

Fichier : [`test_08_02_simultaneite.py`](test_08_02_simultaneite.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `Simultaneite.test_duree_totale` | deux attentes de 0,8 s prennent moins de 1,4 s |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 08-etape-parallele/02-simultaneite
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-23)

- Des fils `daemon` plutôt que `ThreadPoolExecutor`, qui aurait fait attendre la fin des branches à la fermeture du portail.
- Par défaut, toutes les branches en même temps, 4 au plus (`MAX_SIMULTANEES`).
