# 06.04 · Validation par schema.py

Étape : [06 · Étape route : le LLM choisit parmi des branches déclarées](../README.md) · statut : fait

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

- [x] tests verts
- [x] documentation régénérée

## Réalisation (2026-12-22)

- Erreurs : `question` vide, `choices` vide ou qui n'est pas un dictionnaire, choix ou `default` qui ne désigne aucune
  étape (avec suggestion), nom de choix que YAML ne lit pas comme un texte (`yes`, `no`), description qui n'est pas un texte.
- Avertissements : `default` absent (le premier choix sert de défaut), choix sans description, `next`, `next_if`,
  `on_approve` ou `on_reject` sur une route, où ils sont sans effet.
- Phrases en langage courant dans `friendly.py`. `csflow.schema.json` régénéré, `REFERENCE.md` complété à la main,
  README et guide LLM (section 5.15) à jour.
- `workflows/tri_demandes.yaml` ajouté. L'exemple de ce dossier était refusé par `--check` (`user_input` attend `prompt`
  et non `message`) : corrigé.
- 6 tests ajoutés (classes `ControleTests` et `ExempleTests`).
