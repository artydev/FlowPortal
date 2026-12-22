# 06.02 · Réponse hors liste : branche par défaut

Étape : [06 · Étape route : le LLM choisit parmi des branches déclarées](../README.md) · statut : à faire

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

- [ ] tests verts
