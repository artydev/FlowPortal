# 02.05 · Relance si la réponse n'est pas conforme

Étape : [02 · Sortie structurée de l'étape agent (output_schema)](../README.md) · statut : à faire

## Objectif

Si la réponse ne contient pas de JSON valide, une seule relance est faite avec les erreurs ; un second échec donne `status: error` avec un message clair.

## Travail

1. Après un échec d'extraction ou de validation, renvoyer `consigne(prompt, schema, erreurs)`.
2. Limiter à une relance (paramètre `max_retries`, défaut 1 : à discuter).
3. En échec final : `output` explique ce qui manque, `status: error` (donc `continue_on_error` s'applique).

## Tests intermédiaires

Fichier : [`test_02_05_relance.py`](test_02_05_relance.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `Relance.test_relance_reussie` | une première réponse invalide est relancée une fois |
| `Relance.test_echec_final` | deux réponses invalides : status error |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 02-sortie-structuree/05-relance
```

## Fini quand

- [ ] tests verts
