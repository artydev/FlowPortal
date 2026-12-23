# 05.06 · Validation par schema.py

Étape : [05 · Variables d'état (state: et set:)](../README.md) · statut : fait

## Objectif

`--check` signale les variables non déclarées, les types et règles inconnus, et une étape nommée `state`.

## Travail

1. `set:` dans `COMMON_KEYS` ; `state` dans `TOP_KEYS`.
2. Erreur : `set:` vers une variable non déclarée (message avec le nom entre guillemets : « w »).
3. Erreur : `type` ou `reduce` inconnu, ou incompatible (`add` sur une liste).
4. Erreur : une étape d'id `state`.

## Tests intermédiaires

Fichier : [`test_05_06_schema.py`](test_05_06_schema.py) (5 tests).

| Test | Vérifie |
| --- | --- |
| `Schema.test_valide` | un état correct ne donne ni erreur ni clé inconnue |
| `Schema.test_variable_non_declaree` | set: vers une variable inconnue est une erreur |
| `Schema.test_reduce_inconnu` | une règle de fusion inconnue est une erreur |
| `Schema.test_add_sur_liste` | add sur une liste est une erreur |
| `Schema.test_etape_nommee_state` | une étape d'id state est une erreur |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 05-variables-etat/06-schema
```

## Fini quand

- [x] tests verts
- [x] documentation régénérée

## Réalisation (2026-12-22)

- Erreurs : type ou règle inconnus ou incompatibles, `default` ou valeur fixe de `set` impossible à convertir, variable
  non déclarée (avec suggestion), nom de variable illisible dans un gabarit, étape ou entrée nommée `state`.
- Avertissements : lecture d'une variable non déclarée (`{{state.x}}` ou `{"var": "state.x"}`), `{{gabarit}}` dans une
  règle JsonLogic ou dans `default`, où il ne serait pas remplacé.
- Piège signalé : pour une variable `dict`, `{count: 3}` est lu comme une règle JsonLogic. `--check` demande alors
  d'écrire la donnée en texte JSON.
- Les numéros de ligne désignent la variable fautive.
- `csflow.schema.json` régénéré, `REFERENCE.md` complété à la main, guide LLM (section 3.4) et README à jour.
- 11 tests ajoutés (classe `ControleTests`).
