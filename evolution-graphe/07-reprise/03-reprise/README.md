# 07.03 · Reprise depuis l'étape suivante

Étape : [07 · Sauvegarde et reprise d'un lancement](../README.md) · statut : fait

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

- [x] tests verts

## Réalisation (2026-12-23)

- `ctx`, `step_num` et `visits` sont restaurés. Les entrées sont celles de la sauvegarde.
- `workflow_start` porte `run_id`, et `resumed: true` pour une reprise.
- Un verrou (`<run_id>/verrou`, classe `sauvegarde.Verrou`) est tenu pendant l'exécution : une deuxième fenêtre du
  portail ne peut pas reprendre un lancement qui tourne. Le système le lève tout seul si le programme est tué.
- Refus expliqué, sans exécuter d'étape : pas de sauvegarde, sauvegarde abîmée, lancement terminé ou encore en cours.
- 11 tests ajoutés (`tests/test_reprise.py`, classe `RepriseTests`). L'un tue un programme pendant l'étape b, puis reprend.
