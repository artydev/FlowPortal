# 06.02 · Réponse hors liste : branche par défaut

Étape : [06 · Étape route : le LLM choisit parmi des branches déclarées](../README.md) · statut : fait

## Objectif

Un choix inconnu ou une réponse illisible mène à `default`, avec un avertissement, sans arrêter le workflow.

## Travail

1. Après la relance éventuelle (02.05), si le choix reste invalide : `choix = default`, `status: ok`.
2. Émettre un `workflow_warning` (« route : réponse hors liste, branche par défaut »).

## Tests intermédiaires

Fichier : [`test_06_02_hors_liste.py`](test_06_02_hors_liste.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `HorsListe.test_choix_inconnu` | un choix hors liste mène à default |
| `HorsListe.test_reponse_illisible` | une réponse sans JSON mène à default |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 06-etape-route/02-hors-liste
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-22)

- La relance de l'étape 02.05 est reprise telle quelle : une réponse hors liste est redemandée une fois.
- Si elle reste hors liste : `default` (sinon le premier choix), `status: ok`, et un avertissement visible dans
  l'historique, qui cite l'étape, la branche suivie et ce qui n'allait pas.
- `{{id.raison}}` vaut alors « réponse hors liste, branche par défaut ».
- `default` peut être une étape absente de `choices` : elle n'est pas proposée à CSAgent, elle ne sert que de repli.
- 7 tests ajoutés (classe `HorsListeTests`), dont un arrêt demandé pendant la question et une route dans un sous-workflow.
