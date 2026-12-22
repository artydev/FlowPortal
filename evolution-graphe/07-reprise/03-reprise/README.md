# 07.03 · Reprise depuis l'étape suivante

Étape : [07 · Sauvegarde et reprise d'un lancement](../README.md) · statut : à faire

## Objectif

`WorkflowEngine(…, checkpoint_dir=d, resume_from=run_id)` recharge l'état et repart de `current_id` sans rejouer les étapes faites.

## Travail

1. Au démarrage avec `resume_from` : lire `state.json`, restaurer `ctx`, `step_num`, `visits`, partir de `current_id`.
2. Garder le même `run_id` et continuer à écrire dans le même dossier.
3. Émettre `workflow_start` avec `resumed: true` pour le portail.

## Tests intermédiaires

Fichier : [`test_07_03_reprise.py`](test_07_03_reprise.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `Reprise.test_reprend_a_l_etape_suivante` | après un arrêt après a, la reprise exécute b puis fin seulement |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 07-reprise/03-reprise
```

## Fini quand

- [ ] tests verts
