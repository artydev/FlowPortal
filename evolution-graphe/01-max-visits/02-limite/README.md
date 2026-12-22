# 01.02 · Arrêt au-delà de max_visits

Étape : [01 · Limite de passages par étape (max_visits)](../README.md) · statut : à faire

## Objectif

Un passage de trop sur une étape qui a `max_visits: N` arrête le workflow en erreur, avec un message qui nomme l'étape. L'étape n'est **pas** exécutée une N+1e fois.

## Travail

1. Avant d'exécuter une étape, comparer `visits` à `max_visits`.
2. Au dépassement sans `on_max_visits` : émettre `workflow_error` (« étape X : max_visits (N) atteint ») et s'arrêter.
3. Le résultat de `run()` (00.03) a `status: error`.

## Tests intermédiaires

Fichier : [`test_01_02_limite.py`](test_01_02_limite.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `Limite.test_trois_passages_puis_erreur` | l'étape s'exécute 3 fois puis le workflow s'arrête en erreur |
| `Limite.test_message_nomme_l_etape` | le message d'erreur cite l'étape et max_visits |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 01-max-visits/02-limite
```

## Fini quand

- [ ] tests verts
