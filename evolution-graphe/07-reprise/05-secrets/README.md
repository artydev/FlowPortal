# 07.05 · Masquage des secrets

Étape : [07 · Sauvegarde et reprise d'un lancement](../README.md) · statut : fait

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

- [x] tests verts

## Réalisation (2026-12-23)

- `_SECRET_NAME` et `mask()` passent de `portal.py` au nouveau module `masquage.py`, utilisé aussi par `sauvegarde.py`.
- **Conséquence pour une reprise** : `{{env.MA_CLE}}` est relu dans l'environnement, donc intact. En revanche, une étape
  qui reprend le **résultat** d'une étape faite (`{{a.output}}`) où se trouvait la clé reçoit `***`. La reprise
  l'annonce par un avertissement qui nomme ces étapes.
- Une entrée du workflow au nom secret (`api_key`…) n'est jamais écrite. Si elle a gardé la valeur du YAML, elle y est
  relue. Si elle a été saisie au lancement, la reprise est refusée : il faut relancer.
- `PWD` et `OLDPWD` ne sont plus pris pour des mots de passe : c'est le dossier courant sous Linux, et le masquer
  aurait cassé les chemins d'un lancement repris (il était aussi masqué dans l'historique).
- 8 tests ajoutés (`tests/test_reprise.py`, classe `SecretsTests`).
