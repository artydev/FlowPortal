# 07.04 · Refus si le YAML a changé

Étape : [07 · Sauvegarde et reprise d'un lancement](../README.md) · statut : à faire

## Objectif

Si l'empreinte du YAML ne correspond plus, la reprise est refusée avec un message clair, sans exécuter d'étape.

## Travail

1. Comparer `yaml_sha256` à l'empreinte du fichier actuel.
2. Différente : `workflow_error` « le workflow a été modifié depuis ce lancement : relancez-le », résultat `error`.

## Tests intermédiaires

Fichier : [`test_07_04_yaml_modifie.py`](test_07_04_yaml_modifie.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `YamlModifie.test_refus` | un YAML modifié empêche la reprise |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 07-reprise/04-yaml-modifie
```

## Fini quand

- [ ] tests verts
