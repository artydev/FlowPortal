# 01.03 · Sortie de secours on_max_visits

Étape : [01 · Limite de passages par étape (max_visits)](../README.md) · statut : à faire

## Objectif

Avec `on_max_visits: id`, le passage de trop mène à cette étape au lieu d'arrêter le workflow.

## Travail

1. Dans `_run()`, au dépassement, si `on_max_visits` est défini : `current_id = on_max_visits`, sans exécuter l'étape.
2. Émettre un événement `step_skip` avec la raison « max_visits atteint » pour le portail.

## Tests intermédiaires

Fichier : [`test_01_03_redirection.py`](test_01_03_redirection.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `Redirection.test_va_vers_secours` | le passage de trop mène à on_max_visits |
| `Redirection.test_pas_d_erreur` | aucune workflow_error quand on_max_visits est défini |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 01-max-visits/03-redirection
```

## Fini quand

- [ ] tests verts
- [ ] le portail affiche l'étape comme sautée avec la raison
