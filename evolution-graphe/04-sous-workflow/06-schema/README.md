# 04.06 · Validation par schema.py

Étape : [04 · Étape workflow : un workflow comme sous-graphe](../README.md) · statut : à faire

## Objectif

`--check` connaît le type `workflow`, exige `path` et contrôle `inputs`.

## Travail

1. `path` obligatoire (déclaré dans `@register`).
2. `inputs` doit être un dictionnaire.
3. Optionnel : `schema.check_file(chemin)` qui ouvre les sous-workflows et signale un fichier absent ou un appel circulaire avant l'exécution.

## Tests intermédiaires

Fichier : [`test_04_06_schema.py`](test_04_06_schema.py) (3 tests).

| Test | Vérifie |
| --- | --- |
| `Schema.test_type_connu` | le type workflow est connu |
| `Schema.test_path_obligatoire` | path est obligatoire |
| `Schema.test_inputs_dictionnaire` | inputs doit être un dictionnaire |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 04-sous-workflow/06-schema
```

## Fini quand

- [ ] tests verts
- [ ] documentation régénérée
