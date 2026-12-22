# 04.05 · Arrêt propagé à l'enfant

Étape : [04 · Étape workflow : un workflow comme sous-graphe](../README.md) · statut : à faire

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

- [ ] tests verts
