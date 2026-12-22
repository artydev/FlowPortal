# 03.04 · Chemin parcouru enregistré dans l'historique

Étape : [03 · Vue graphe dans le portail](../README.md) · statut : à faire

## Objectif

Chaque lancement enregistré dans `runs.jsonl` contient `path` : les ids des étapes dans l'ordre où elles ont démarré, répétitions comprises, pour le surligner dans la vue graphe.

## Travail

1. Dans `RunRecorder.on_event`, ajouter l'id à `self._path` à chaque `step_start`.
2. L'écrire dans l'enregistrement (`finish`) ; le limiter à 500 entrées comme `MAX_STEP_RUNS`.

## Tests intermédiaires

Fichier : [`test_03_04_chemin_parcouru.py`](test_03_04_chemin_parcouru.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `CheminParcouru.test_path_enregistre` | l'enregistrement contient le chemin, répétitions comprises |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 03-vue-graphe/04-chemin-parcouru
```

## Fini quand

- [ ] tests verts
