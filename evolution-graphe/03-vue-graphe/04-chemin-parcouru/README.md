# 03.04 · Chemin parcouru enregistré dans l'historique

Étape : [03 · Vue graphe dans le portail](../README.md) · statut : fait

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

- [x] tests verts

## Réalisation (2026-12-22)

- `RunRecorder` note l'étape à chaque `step_start` et écrit `path` dans `runs.jsonl`.
- La limite est la constante `MAX_PATH = 500` de `portal.py`, qui n'importe pas le moteur.
- Une étape sautée (`skip_if`, `max_visits`) ne démarre pas : elle n'est pas dans `path`. La vue graphe (05) retrouve
  les arêtes qui passent par elle.
- Les lancements déjà enregistrés n'ont pas de `path` ; ils restent lisibles.
- 2 tests ajoutés à `tests/test_portal.py` (classe `RecorderTests`).
