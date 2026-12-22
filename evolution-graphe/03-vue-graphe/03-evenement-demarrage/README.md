# 03.03 · next_if transmis au démarrage

Étape : [03 · Vue graphe dans le portail](../README.md) · statut : à faire

## Objectif

L'événement `workflow_start` transmet déjà `next`, `on_approve`, `on_reject` ; on y ajoute `next_if` pour que l'interface classique et le portail dessinent les branches.

## Travail

1. Dans `engine._run()`, ajouter `"next_if": s.get("next_if")` à chaque étape de `workflow_start`.
2. Vérifier que `RunRecorder.on_event` ignore la clé sans erreur.

## Tests intermédiaires

Fichier : [`test_03_03_evenement_demarrage.py`](test_03_03_evenement_demarrage.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `EvenementDemarrage.test_next_if_dans_workflow_start` | workflow_start contient next_if pour chaque étape |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 03-vue-graphe/03-evenement-demarrage
```

## Fini quand

- [ ] tests verts
