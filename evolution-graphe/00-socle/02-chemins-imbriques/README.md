# 00.02 · Gabarits sur des chemins imbriqués

Étape : [00 · Socle commun](../README.md) · statut : fait

## Objectif

Permettre `{{etape.data.champ}}` et `{{etape.liste.0}}`. Aujourd'hui `_raw_value()` ne lit qu'un niveau (`etape.champ`), alors que `jsonlogic._var()` parcourt déjà les chemins.

## Travail

1. Dans `engine._raw_value()`, parcourir tout le chemin après l'id d'étape (dictionnaires, puis index de listes), comme `jsonlogic._var()`.
2. Rendre les valeurs non scalaires (dict, list) en JSON compact (`json.dumps(..., ensure_ascii=False)`) dans `resolve()`.
3. Garder `output` comme champ par défaut et la chaîne vide pour un chemin absent.
4. Mettre à jour la section « Champs de sortie » du README.

## Tests intermédiaires

Fichier : [`test_00_02_chemins_imbriques.py`](test_00_02_chemins_imbriques.py) (5 tests).

| Test | Vérifie |
| --- | --- |
| `CheminsImbriques.test_un_niveau_inchange` | {{a}} et {{a.returncode}} se comportent comme avant |
| `CheminsImbriques.test_champ_imbrique` | {{a.data.urgence}} lit un champ imbriqué |
| `CheminsImbriques.test_index_de_liste` | {{a.data.tags.1}} lit un élément de liste |
| `CheminsImbriques.test_chemin_absent_donne_chaine_vide` | un chemin absent donne une chaîne vide |
| `CheminsImbriques.test_valeur_non_scalaire_en_json` | un dict ou une liste est rendu en JSON |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 00-socle/02-chemins-imbriques
```

## Fini quand

- [x] tests verts
- [x] `{{a}}` et `{{a.returncode}}` inchangés

## Réalisation (2026-12-21)

Code (`engine.py`) :

- `_raw_value()` : après l'id d'étape, si le champ existe tel quel dans le résultat, il est rendu
  directement (compatibilité : un nom de champ contenant un point se lit comme avant). Sinon le chemin
  est parcouru avec `jsonlogic._var()`, la même fonction que `{"var": …}` dans `next_if` : les deux
  syntaxes lisent donc exactement les mêmes chemins (clés, index de listes, index négatifs compris).
  Un chemin absent donne la chaîne vide.
- `resolve()` passe par `_as_text()` : un dict ou une liste devient du JSON compact
  (`ensure_ascii=False`, sans espaces), le reste passe par `str()` comme avant (`None` reste `"None"`).
- `resolve_expr()` (expressions `transform` et `skip_if`) n'est pas touché : il reçoit toujours la
  valeur Python brute, désormais aussi pour un chemin imbriqué (`len({{a.value.tags}})`).

Seul changement visible pour un workflow existant : un dict ou une liste inséré dans un texte
(en pratique `{{x.value}}` d'une étape `transform`, ou un input non scalaire) s'affiche en JSON
au lieu de la représentation Python (`["a"]` au lieu de `['a']`). Aucun workflow de `workflows/`
n'utilise ce cas.

Tests ajoutés à `tests/test_engine.py`, classe `CheminsImbriquesTests` (6 tests) : chemin
clé / index / clé, JSON compact et accents, scalaires inchangés, chemin dans une chaîne, champ
dont le nom contient un point, workflow `transform` puis `end` de bout en bout.

Vérifié : 5/5 ici, 396/396 dans la suite existante, `engine.py --check` sans erreur sur les
35 workflows, aucune régression dans les autres étapes de `lancer_tests.py`.
