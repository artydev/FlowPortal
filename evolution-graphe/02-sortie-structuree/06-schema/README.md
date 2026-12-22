# 02.06 · Validation par schema.py

Étape : [02 · Sortie structurée de l'étape agent (output_schema)](../README.md) · statut : fait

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

- [x] tests verts
- [x] documentation à jour

## Réalisation (2026-12-22)

- Le contrôle est dans `sortie_structuree.verifier_schema()`, réutilisable par l'étape `route` (06).
- Erreurs : type non géré, racine autre que `object`, `required` / `properties` / `enum` mal formés, valeur
  d'`enum` qui contredit le type, borne qui n'est pas un nombre, `minimum` > `maximum`, nom de champ non textuel.
- Avertissements : mot-clé JSON Schema non géré (`pattern`…), champ de `required` absent de `properties`,
  `yes` / `no` sans guillemets dans un `enum`.
- `REFERENCE.md` est complété à la main, **pas** régénéré (voir 01.04) ; `csflow.schema.json` est régénéré.
- 5 tests ajoutés à `tests/test_schema.py` (classe `OutputSchemaTests`), et 1 test de la démo.
