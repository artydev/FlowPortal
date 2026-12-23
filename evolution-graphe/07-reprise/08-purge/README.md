# 07.08 · Purge des anciennes sauvegardes

Étape : [07 · Sauvegarde et reprise d'un lancement](../README.md) · statut : fait

## Objectif

Les sauvegardes ne s'accumulent pas : on garde les N plus récentes (proposition : 50, comme l'ordre de grandeur de `runs.jsonl`).

## Travail

1. `sauvegarde.purger(dossier, garder=50)` supprime les dossiers de lancement les plus anciens (date de modification).
2. Appeler la purge au démarrage du portail.

## Tests intermédiaires

Fichier : [`test_07_08_purge.py`](test_07_08_purge.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `Purge.test_garde_les_plus_recentes` | purger garde les N dossiers les plus récents |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 07-reprise/08-purge
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-23)

- La purge passe au démarrage du portail. Un lancement en cours dans une autre fenêtre n'est jamais effacé.
- Seuls les fichiers écrits par FlowPortal sont supprimés : un dossier qui contient autre chose est laissé en place.
- 3 tests ajoutés (`tests/test_reprise.py`, classe `PurgeTests`).
- **Reste à faire par l'équipe** : valider le nombre (D8).
