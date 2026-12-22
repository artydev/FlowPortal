# 01.04 · Validation par schema.py

Étape : [01 · Limite de passages par étape (max_visits)](../README.md) · statut : fait

## Objectif

`max_visits` et `on_max_visits` sont des mots-clés connus de toute étape, contrôlés par `--check`.

## Travail

1. Ajouter les deux clés à `COMMON_KEYS` (description en français, non obligatoires).
2. Erreur si `max_visits` n'est pas un entier ≥ 1.
3. Erreur si `on_max_visits` vise une étape inexistante (même contrôle que `next`).
4. Avertissement si `on_max_visits` est présent sans `max_visits`.
5. Régénérer `REFERENCE.md` (`python engine.py --nodes --md`) et `csflow.schema.json`.

## Tests intermédiaires

Fichier : [`test_01_04_schema.py`](test_01_04_schema.py) (5 tests).

| Test | Vérifie |
| --- | --- |
| `Schema.test_cles_declarees` | COMMON_KEYS contient max_visits et on_max_visits |
| `Schema.test_pas_d_avertissement_cle_inconnue` | max_visits n'est plus signalé comme clé inconnue |
| `Schema.test_valeur_invalide` | max_visits doit être un entier >= 1 |
| `Schema.test_cible_inexistante` | on_max_visits vers une étape inconnue est une erreur |
| `Schema.test_on_max_visits_seul` | on_max_visits sans max_visits donne un avertissement |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 01-max-visits/04-schema
```

## Fini quand

- [x] tests verts
- [x] documentation régénérée

## Réalisation (2026-12-22)

- `max_visits` et `on_max_visits` sont dans `COMMON_KEYS`, donc connus de toute étape, de l'aide
  (`--nodes`) et de l'autocomplétion VS Code.
- Erreurs : `max_visits` qui n'est pas un entier ≥ 1 (`true`, `2.5` et une valeur vide sont refusés),
  `on_max_visits` vers une étape inexistante ou vers l'étape elle-même (ajout par rapport à la
  feuille de route : ce réglage ne peut que tourner en rond).
- Avertissement : `on_max_visits` sans `max_visits`.
- `friendly.py` traduit ces messages en langage courant pour le portail.
- `csflow.schema.json` est régénéré ; trois descriptions déjà périmées (`csagent_url` deux fois,
  `expression`) sont mises à jour au passage.
- `REFERENCE.md` est complété à la main, **pas** régénéré : il contient des sections écrites à la
  main (client MCP, mode MCP, chemins imbriqués) que `--nodes --md` effacerait.
- `README.md` et `CSFLOW_LLM_GUIDE.md` décrivent les deux mots-clés.
- 5 tests ajoutés à `tests/test_schema.py` (classe `MaxVisitsTests`).
