# 01.05 · Alerte : étape agent dans un cycle sans limite

Étape : [01 · Limite de passages par étape (max_visits)](../README.md) · statut : à faire

## Objectif

`--check` avertit quand une étape `agent` fait partie d'un cycle (via `next`, `next_if`, `on_approve`, `on_reject`) et n'a pas de `max_visits`.

## Travail

1. Construire dans `schema.py` le graphe des arêtes (la même fonction servira la vue graphe, étape 03).
2. Détecter les cycles (composantes fortement connexes, Tarjan ou Kosaraju).
3. Avertir pour chaque étape `agent` d'un cycle sans `max_visits`.
4. Décision d'équipe : avertissement ou erreur (question ouverte du document).

## Tests intermédiaires

Fichier : [`test_01_05_alerte_cycle_agent.py`](test_01_05_alerte_cycle_agent.py) (3 tests).

| Test | Vérifie |
| --- | --- |
| `AlerteCycle.test_alerte_sans_max_visits` | agent dans un cycle sans max_visits : avertissement |
| `AlerteCycle.test_pas_d_alerte_avec_max_visits` | agent dans un cycle avec max_visits : pas d'avertissement |
| `AlerteCycle.test_pas_d_alerte_hors_cycle` | agent hors cycle : pas d'avertissement |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 01-max-visits/05-alerte-cycle-agent
```

## Fini quand

- [ ] tests verts
- [ ] décision avertissement / erreur notée dans AVANCEMENT.md
