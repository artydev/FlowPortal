# 01.05 · Alerte : étape agent dans un cycle sans limite

Étape : [01 · Limite de passages par étape (max_visits)](../README.md) · statut : fait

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

- [x] tests verts
- [x] décision avertissement / erreur notée dans AVANCEMENT.md

## Réalisation (2026-12-22)

- `schema.aretes(steps)` construit les arêtes (`from`, `to`, `kind`) selon les mêmes règles que
  `WorkflowEngine._next_id()` ; `schema.cycles(steps)` donne les boucles dans l'ordre du YAML.
  La vue graphe (étape 03) les réutilisera.
- `--check` avertit pour chaque étape `agent` d'une boucle **que rien ne limite**. Précision par
  rapport à la feuille de route : si une autre étape de la boucle a `max_visits`, la boucle est déjà
  bornée et il n'y a pas d'avertissement. Si la sortie `on_max_visits` de cette étape relance la
  boucle, l'avertissement reste.
- Une boucle qui passe par un refus humain (`on_reject`) déclenche aussi l'avertissement.
- Le contrôle se fait seulement si le fichier n'a pas d'erreur. Aucun workflow du dépôt n'est concerné.
- Avertissement ou erreur (D2) : **avertissement**, retenu par défaut. C'est ce que vérifient les tests
  et les workflows déjà écrits par les équipes restent exécutables. À confirmer par l'équipe.
- 5 tests ajoutés à `tests/test_schema.py` (classe `MaxVisitsTests`).
