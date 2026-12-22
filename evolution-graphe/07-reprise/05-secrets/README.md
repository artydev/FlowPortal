# 07.05 · Masquage des secrets

Étape : [07 · Sauvegarde et reprise d'un lancement](../README.md) · statut : à faire

## Objectif

Les valeurs des variables d'environnement dont le nom ressemble à un secret (`*_API_KEY`, `*TOKEN*`, `*PASSWORD*`…) n'apparaissent jamais dans `state.json`.

## Travail

1. Réutiliser l'expression `_SECRET_NAME` de `portal.py` (la déplacer dans un module commun).
2. Avant l'écriture, remplacer dans tout le `ctx` les valeurs de ces variables par `***`.
3. Documenter la conséquence : une étape reprise qui avait besoin de ce secret le relit dans l'environnement.

## Tests intermédiaires

Fichier : [`test_07_05_secrets.py`](test_07_05_secrets.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `Secrets.test_secret_absent` | la valeur d'une variable secrète n'est pas écrite |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 07-reprise/05-secrets
```

## Fini quand

- [ ] tests verts
