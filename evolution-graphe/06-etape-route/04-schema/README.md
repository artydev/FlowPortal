# 06.04 · Validation par schema.py

Étape : [06 · Étape route : le LLM choisit parmi des branches déclarées](../README.md) · statut : à faire

## Objectif

`--check` vérifie que `choices` n'est pas vide, que chaque choix et `default` désignent des étapes existantes.

## Travail

1. `question` et `choices` obligatoires (déclarés dans `@register`).
2. Erreur : un id de `choices` ou `default` qui n'est pas une étape.
3. Avertissement : pas de `default` (proposition : le premier choix sert de défaut).

## Tests intermédiaires

Fichier : [`test_06_04_schema.py`](test_06_04_schema.py) (4 tests).

| Test | Vérifie |
| --- | --- |
| `Schema.test_valide` | une route correcte ne donne pas d'erreur |
| `Schema.test_choix_inexistant` | un choix qui n'est pas une étape est une erreur |
| `Schema.test_choices_vide` | choices vide est une erreur |
| `Schema.test_default_inexistant` | default inexistant est une erreur |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 06-etape-route/04-schema
```

## Fini quand

- [ ] tests verts
- [ ] documentation régénérée
