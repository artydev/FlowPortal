# 00.02 · Gabarits sur des chemins imbriqués

Étape : [00 · Socle commun](../README.md) · statut : à faire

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

- [ ] tests verts
- [ ] `{{a}}` et `{{a.returncode}}` inchangés
