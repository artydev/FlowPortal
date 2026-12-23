# 04.03 · Erreur dans l'enfant

Étape : [04 · Étape workflow : un workflow comme sous-graphe](../README.md) · statut : fait

## Objectif

Une étape en échec dans l'enfant met l'étape `workflow` en erreur ; le parent s'arrête, sauf `continue_on_error`.

## Travail

1. `status: error` si le résultat de l'enfant est `error` ; `output` = message d'erreur de l'enfant.
2. Un arrêt de l'enfant (`cancelled`) arrête aussi le parent.

## Tests intermédiaires

Fichier : [`test_04_03_erreurs_enfant.py`](test_04_03_erreurs_enfant.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `ErreursEnfant.test_parent_arrete` | l'erreur de l'enfant arrête le parent |
| `ErreursEnfant.test_continue_on_error` | avec continue_on_error, le parent continue |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 04-sous-workflow/03-erreurs-enfant
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-22)

- L'erreur de l'enfant devient celle de l'étape `workflow` : même message, `status: error`. Le parent s'arrête, sauf
  `continue_on_error`.
- Les étapes réussies avant l'échec restent lisibles : `{{appel.steps.avant.output}}`.
- Si l'enfant est refusé avant sa première étape (faute dans son YAML), le message commence par le nom de son fichier.
- Dans le résultat d'un lancement, le bandeau d'erreur nomme l'étape de l'enfant (`appel/casse`).
- 4 tests ajoutés.
