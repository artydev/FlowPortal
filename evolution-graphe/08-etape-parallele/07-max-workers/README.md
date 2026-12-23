# 08.07 · Limite de simultanéité (max_workers)

Étape : [08 · Étape parallel](../README.md) · statut : fait

## Objectif

`max_workers` limite le nombre de branches exécutées en même temps.

## Travail

1. Paramètre `max_workers` (entier ≥ 1) déclaré dans `@register`.
2. `max_workers: 1` revient à une exécution en série.

## Tests intermédiaires

Fichier : [`test_08_07_max_workers.py`](test_08_07_max_workers.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `MaxWorkers.test_en_serie` | max_workers: 1 exécute les branches l'une après l'autre |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 08-etape-parallele/07-max-workers
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-23)

- `max_workers` au-delà du nombre de branches est sans effet ; 0, un texte ou un booléen sont refusés par `--check`.
