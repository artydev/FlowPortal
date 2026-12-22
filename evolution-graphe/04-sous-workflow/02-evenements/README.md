# 04.02 · Événements de l'enfant transmis au parent

Étape : [04 · Étape workflow : un workflow comme sous-graphe](../README.md) · statut : à faire

## Objectif

Les événements de l'enfant remontent au portail avec un id préfixé (`appel/salut`), pour afficher ses étapes imbriquées sous l'étape parente.

## Travail

1. Envelopper `event_callback` : `step_id` devient `<id parent>/<id enfant>`.
2. Ne pas transmettre `workflow_start` / `workflow_done` de l'enfant comme tels (les renommer `subworkflow_start` / `subworkflow_done`).
3. Transmettre aussi `approval_wait`, `input_wait`, `cancel`, `sandbox_roots`.

## Tests intermédiaires

Fichier : [`test_04_02_evenements.py`](test_04_02_evenements.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `Evenements.test_ids_prefixes` | les étapes de l'enfant apparaissent comme appel/salut |
| `Evenements.test_un_seul_workflow_done` | un seul workflow_done : celui du parent |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 04-sous-workflow/02-evenements
```

## Fini quand

- [ ] tests verts
- [ ] le portail affiche les étapes de l'enfant sous l'étape parente
