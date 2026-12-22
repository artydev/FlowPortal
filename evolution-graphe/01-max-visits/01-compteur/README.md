# 01.01 · Compteur de passages dans ctx

Étape : [01 · Limite de passages par étape (max_visits)](../README.md) · statut : fait

## Objectif

Chaque passage sur une étape incrémente `self.visits[id]`, exposé dans `ctx[id]['visits']` (utilisable dans `{{a.visits}}` et `{"var": "a.visits"}`).

## Travail

1. Initialiser `self.visits = {}` dans `__init__`.
2. Incrémenter avant l'exécution de l'étape (y compris une étape sautée par `skip_if`).
3. Après l'exécution, écrire `visits` dans le résultat stocké dans `ctx[id]`.

## Tests intermédiaires

Fichier : [`test_01_01_compteur.py`](test_01_01_compteur.py) (3 tests).

| Test | Vérifie |
| --- | --- |
| `Compteur.test_visits_dans_ctx` | ctx[a]['visits'] vaut le nombre de passages |
| `Compteur.test_visits_dans_un_gabarit` | {{a.visits}} est utilisable dans un message |
| `Compteur.test_un_seul_passage` | une étape exécutée une fois a visits == 1 |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 01-max-visits/01-compteur
```

## Fini quand

- [x] tests verts
- [x] une étape exécutée une fois a `visits == 1`

## Réalisation (2026-12-22)

- `WorkflowEngine.visits` (`{id: nombre}`) est incrémenté à chaque passage, avant `skip_if` : une
  étape sautée compte aussi.
- Le nombre est rangé avec le résultat de l'étape par `_store()`, y compris pour une étape sautée,
  en erreur ou `end`. Il se lit avec `{{a.visits}}` et `{"var": "a.visits"}`.
- À l'intérieur de l'étape elle-même, `{{a.visits}}` donne le nombre de passages **déjà terminés**
  (vide au premier) : le résultat du passage en cours n'existe pas encore.
- 2 tests ajoutés à `tests/test_engine.py` (classe `MaxVisitsTests`).
