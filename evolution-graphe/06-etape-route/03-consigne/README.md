# 06.03 · Question envoyée au LLM

Étape : [06 · Étape route : le LLM choisit parmi des branches déclarées](../README.md) · statut : à faire

## Objectif

Le prompt envoyé contient la question, chaque id de choix et sa description.

## Travail

1. Composer : question, puis « Réponds par l'un de ces choix : » et la liste `id : description`.
2. Ajouter la consigne JSON de `sortie_structuree.consigne`.

## Tests intermédiaires

Fichier : [`test_06_03_consigne.py`](test_06_03_consigne.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `Consigne.test_prompt_complet` | le prompt contient la question et tous les choix |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 06-etape-route/03-consigne
```

## Fini quand

- [ ] tests verts
