# 04.02 · Événements de l'enfant transmis au parent

Étape : [04 · Étape workflow : un workflow comme sous-graphe](../README.md) · statut : fait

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

- [x] tests verts
- [x] le portail affiche les étapes de l'enfant sous l'étape parente

## Réalisation (2026-12-22)

- `WorkflowEngine._relais()` transmet les événements de l'enfant : `step_id` devient `appel/salut`, et un champ
  `parent` (`appel`) dit quelle étape a appelé. Deux niveaux donnent `a/b/salut`.
- `workflow_error` et `workflow_cancelled` sont renommés aussi (`subworkflow_error`, `subworkflow_cancelled`), en plus
  de `_start` et `_done` : sinon une erreur tolérée par `continue_on_error` marquait tout le lancement en échec.
- Historique : les étapes de l'enfant sont rangées dans `children` de l'étape appelante. `path` ne contient que les
  étapes du workflow principal, donc l'onglet Graphe est inchangé. Les fichiers écrits par l'enfant sont listés.
- Portail et chat : les étapes de l'enfant s'affichent en retrait sous l'étape appelante, pendant le lancement et
  dans le résultat. Une validation ou une saisie demandée par l'enfant est montrée sur la bonne étape.
- Interface classique : les étapes de l'enfant sont dans le journal, pas dans le graphe.
- Serveur MCP : la progression ne compte que les étapes du workflow principal.
- `user_input` dans un enfant écrit par défaut dans `tmp/saisie/appel/<id>.txt`, pour ne pas écraser celui du parent.
- 12 tests Python et 2 tests JavaScript ajoutés.
