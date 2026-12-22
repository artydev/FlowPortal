# 04.05 · Arrêt propagé à l'enfant

Étape : [04 · Étape workflow : un workflow comme sous-graphe](../README.md) · statut : fait

## Objectif

Le bouton **Arrêter** arrête aussi le sous-workflow en cours, avant son étape suivante.

## Travail

1. Passer le même `threading.Event` `cancel` à l'enfant.
2. Le résultat du parent est `cancelled`.

## Tests intermédiaires

Fichier : [`test_04_05_annulation.py`](test_04_05_annulation.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `Annulation.test_arret_dans_l_enfant` | un arrêt pendant l'enfant empêche ses étapes suivantes |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 04-sous-workflow/05-annulation
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-22)

- L'enfant reçoit le même `threading.Event` que son parent (fait avec `sous_moteur()` en 04.01) : il s'arrête avant son
  étape suivante, et un script, une commande ou un agent en cours est interrompu tout de suite.
- Le résultat du parent est `cancelled`, même avec `continue_on_error`.
- Dans l'historique, l'étape de l'enfant et l'étape appelante sont toutes deux marquées arrêtées.
- 2 tests ajoutés.
