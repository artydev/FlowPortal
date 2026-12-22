# 08.05 · Arrêt pendant les branches

Étape : [08 · Étape parallel](../README.md) · statut : à faire

## Objectif

**Arrêter** interrompt toutes les branches en cours (scripts python et shell tués avec leurs processus fils).

## Travail

1. Passer le même `cancel` à chaque branche (les nœuds shell et python le gèrent déjà).
2. Ne pas démarrer les branches en attente une fois l'arrêt demandé.

## Tests intermédiaires

Fichier : [`test_08_05_annulation.py`](test_08_05_annulation.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `Annulation.test_arret_rapide` | un arrêt interrompt une branche de 5 s en moins de 3 s |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 08-etape-parallele/05-annulation
```

## Fini quand

- [ ] tests verts
