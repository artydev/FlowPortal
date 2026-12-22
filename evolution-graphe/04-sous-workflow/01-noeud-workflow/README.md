# 04.01 · Nœud workflow : appel et sortie

Étape : [04 · Étape workflow : un workflow comme sous-graphe](../README.md) · statut : à faire

## Objectif

L'étape `workflow` exécute `path` avec `inputs`, et renvoie `{output, steps, status}`.

## Travail

1. Créer `nodes/workflow_node.py` avec `@register("workflow", params={path, inputs})`.
2. Le moteur doit passer au nœud le dossier du workflow parent (nouveau paramètre interne `_base_dir`).
3. Créer un `WorkflowEngine(chemin, inputs=…)` et appeler `run()` (00.03).
4. `output` = `message` du résultat, `steps` = `ctx` de l'enfant, `status` = ok / error.

## Tests intermédiaires

Fichier : [`test_04_01_noeud_workflow.py`](test_04_01_noeud_workflow.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `NoeudWorkflow.test_sortie_du_sous_workflow` | output vaut le message de end de l'enfant, avec les entrées transmises |
| `NoeudWorkflow.test_ctx_de_l_enfant` | {{appel.steps.salut.output}} lit une étape de l'enfant |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 04-sous-workflow/01-noeud-workflow
```

## Fini quand

- [ ] tests verts
