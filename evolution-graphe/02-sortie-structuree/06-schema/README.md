# 02.06 · Validation par schema.py

Étape : [02 · Sortie structurée de l'étape agent (output_schema)](../README.md) · statut : à faire

## Objectif

`--check` accepte `output_schema` sur une étape `agent` et signale un schéma mal formé avant l'exécution.

## Travail

1. La clé est connue grâce à `@register` (sous-étape 04).
2. Contrôler le schéma lui-même : `type` parmi les valeurs gérées, `required` est une liste, `enum` est une liste.
3. Régénérer `REFERENCE.md` et `csflow.schema.json`.

## Tests intermédiaires

Fichier : [`test_02_06_schema.py`](test_02_06_schema.py) (3 tests).

| Test | Vérifie |
| --- | --- |
| `Schema.test_cle_connue` | output_schema n'est pas signalé comme clé inconnue |
| `Schema.test_type_inconnu` | un type inconnu dans le schéma est une erreur |
| `Schema.test_required_pas_une_liste` | required doit être une liste |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 02-sortie-structuree/06-schema
```

## Fini quand

- [ ] tests verts
- [ ] documentation régénérée
