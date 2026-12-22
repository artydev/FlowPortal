# 06.01 · Le choix du LLM détermine l'étape suivante

Étape : [06 · Étape route : le LLM choisit parmi des branches déclarées](../README.md) · statut : à faire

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

- [ ] tests verts
