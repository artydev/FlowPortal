# 06.01 · Le choix du LLM détermine l'étape suivante

Étape : [06 · Étape route : le LLM choisit parmi des branches déclarées](../README.md) · statut : fait

## Objectif

L'étape `route` renvoie `{output: choix, choix, raison, status}` et le moteur suit `choix`.

## Travail

1. Créer `nodes/route_node.py` : construire le schéma `{choix: {enum: [ids]}, raison: string}` et réutiliser l'appel de l'étape agent avec `output_schema` (02).
2. Dans `engine._next_id()`, pour le type `route`, renvoyer `result['choix']`.
3. Exposer `raison` dans `ctx` et dans l'événement `step_done`.

## Tests intermédiaires

Fichier : [`test_06_01_choix.py`](test_06_01_choix.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `Choix.test_suit_le_choix` | le choix du LLM désigne l'étape suivante |
| `Choix.test_raison_dans_ctx` | la raison donnée est gardée dans ctx |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 06-etape-route/01-choix
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-22)

- `nodes/route_node.py` pose la question avec le schéma `{choix: {enum: [ids]}, raison}`. L'échange (consigne JSON,
  contrôle, relance) a été sorti de l'étape `agent` dans `agent_node.demander_json()`, commun aux deux étapes ;
  l'étape `agent` se comporte comme avant.
- `raison` n'est pas obligatoire dans la réponse : un bon choix sans raison est accepté, sans relance.
- Étape sautée par `skip_if`, ou erreur tolérée par `continue_on_error` : la branche par défaut est suivie.
- Une erreur de CSAgent (injoignable, quota) reste une erreur : elle arrête le workflow, elle ne mène pas à `default`.
- 8 tests ajoutés (`tests/test_route.py`, classe `ChoixTests`).
