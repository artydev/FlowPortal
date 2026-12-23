# 04.04 · Garde-fous : appels circulaires, profondeur, fichier absent

Étape : [04 · Étape workflow : un workflow comme sous-graphe](../README.md) · statut : fait

## Objectif

Un workflow qui s'appelle lui-même (directement ou non) est refusé, la profondeur est limitée (3 niveaux proposés) et un fichier absent donne une erreur claire.

## Travail

1. Transmettre à l'enfant la pile des chemins déjà ouverts (paramètre interne `_pile`).
2. Refuser un chemin déjà présent dans la pile : « appel circulaire : a.yaml → b.yaml → a.yaml ».
3. Refuser au-delà de `MAX_PROFONDEUR = 3`.
4. Fichier absent : `status: error`, « sous-workflow introuvable : … » (sans `sys.exit` du moteur).

## Tests intermédiaires

Fichier : [`test_04_04_garde_fous.py`](test_04_04_garde_fous.py) (3 tests).

| Test | Vérifie |
| --- | --- |
| `GardeFous.test_appel_circulaire` | un workflow qui s'appelle lui-même est refusé |
| `GardeFous.test_profondeur` | au-delà de 3 niveaux, l'appel est refusé |
| `GardeFous.test_fichier_absent` | un sous-workflow absent donne une erreur claire |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 04-sous-workflow/04-garde-fous
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-22)

- La pile des fichiers ouverts est la propriété `WorkflowEngine.pile`, déduite du moteur parent (au lieu d'un paramètre
  `_pile`). `refus()` la compare au fichier demandé avant de l'ouvrir ; `--check` (06) utilise la même fonction.
- `MAX_PROFONDEUR = 3` : trois niveaux sous le workflow principal (décision D6, valeur proposée).
- Un sous-workflow au YAML illisible met aussi l'étape en erreur, sans interrompre le moteur.
- Ajout non prévu : un brouillon écrit depuis le chat n'écrit que dans `output/` et `documents/`. Appelé par un workflow
  sans restriction, il y échappait ; `sandbox_for` lui rend son bac à sable.
- 5 tests ajoutés.
