# 07.04 · Refus si le YAML a changé

Étape : [07 · Sauvegarde et reprise d'un lancement](../README.md) · statut : fait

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

- [x] tests verts

## Réalisation (2026-12-23)

- `sauvegarde.charger()` compare les empreintes : « le workflow a été modifié depuis ce lancement : relancez-le ».
- Le contrôle passe avant la validation du fichier : un YAML modifié et invalide est annoncé comme modifié.
- Remettre le fichier dans son état d'origine rend la reprise possible ; un changement de fins de ligne ne compte pas.
- Limite : l'empreinte ne couvre que le workflow lancé. Un sous-workflow modifié est exécuté dans sa nouvelle version.
- 3 tests ajoutés (`tests/test_reprise.py`, classe `YamlModifieTests`).
