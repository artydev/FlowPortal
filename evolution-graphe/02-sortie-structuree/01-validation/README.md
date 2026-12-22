# 02.01 · Validation d'un JSON contre un schéma

Étape : [02 · Sortie structurée de l'étape agent (output_schema)](../README.md) · statut : fait

## Objectif

`sortie_structuree.valider(donnees, schema)` renvoie la liste des erreurs en français ([] si valide).

## Travail

1. Créer `sortie_structuree.py` (aucune dépendance externe).
2. Gérer : `type` (object, string, integer, number, boolean, array), `required`, `properties`, `enum`, `minimum`, `maximum`, `items`.
3. Un booléen n'est pas un entier ; 3.5 n'est pas un entier.
4. Messages avec le chemin du champ : « urgence : 7 > maximum 5 ».

## Tests intermédiaires

Fichier : [`test_02_01_validation.py`](test_02_01_validation.py) (6 tests).

| Test | Vérifie |
| --- | --- |
| `Validation.test_valide` | un objet conforme ne donne aucune erreur |
| `Validation.test_champ_obligatoire` | un champ required manquant est signalé |
| `Validation.test_enum` | une valeur hors enum est signalée |
| `Validation.test_bornes` | minimum et maximum sont contrôlés |
| `Validation.test_types` | un booléen ou un décimal n'est pas un entier |
| `Validation.test_items_et_imbrication` | items des listes et objets imbriqués sont contrôlés |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 02-sortie-structuree/01-validation
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-22)

- `sortie_structuree.py` est créé à la racine du dépôt, en bibliothèque standard seule.
- Chaque erreur commence par le chemin du champ : « urgence : 7 > maximum 5 »,
  « auteur.nom : champ obligatoire manquant », « tags[1] : 1 n'est pas un texte (string) ».
- Un champ en plus, absent du schéma, est accepté (comme en JSON Schema).
- `true` n'est jamais confondu avec `1`, ni pour un entier ni dans un `enum`.
- `4.0` est refusé pour un `integer` (JSON Schema l'accepterait) : le gabarit afficherait « 4.0 ».
- 7 tests ajoutés (`tests/test_sortie_structuree.py`, classe `ValiderTests`).
