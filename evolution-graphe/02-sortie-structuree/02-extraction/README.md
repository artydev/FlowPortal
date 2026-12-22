# 02.02 · Extraction du JSON d'une réponse

Étape : [02 · Sortie structurée de l'étape agent (output_schema)](../README.md) · statut : fait

## Objectif

`sortie_structuree.extraire_json(texte)` retrouve le JSON dans la réponse du LLM, même entouré de texte ou d'un bloc ```json.

## Travail

1. Essayer d'abord `json.loads` sur le texte entier.
2. Sinon, prendre le **dernier** bloc ```json … ``` (ou ``` … ```).
3. Sinon, le dernier objet `{…}` équilibré du texte.
4. Renvoyer `None` si rien n'est lisible.

## Tests intermédiaires

Fichier : [`test_02_02_extraction.py`](test_02_02_extraction.py) (5 tests).

| Test | Vérifie |
| --- | --- |
| `Extraction.test_json_brut` | un JSON seul est lu tel quel |
| `Extraction.test_bloc_markdown` | un bloc ```json est extrait |
| `Extraction.test_texte_autour` | un objet entouré de texte est trouvé |
| `Extraction.test_dernier_bloc` | avec plusieurs blocs, le dernier gagne |
| `Extraction.test_rien` | sans JSON, renvoie None |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 02-sortie-structuree/02-extraction
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-22)

- Un bloc d'un autre langage (```python…) est ignoré ; un bloc ``` sans langage est essayé.
- Les accolades et les ``` placés dans une chaîne JSON ne trompent pas l'extraction.
- Réponse coupée ou dernier bloc ```json mal écrit : `None`, donc une relance. On ne prend ni un
  morceau d'objet imbriqué, ni une version antérieure de la réponse.
- `NaN` et `Infinity`, que Python lirait, sont refusés : ils échapperaient aux bornes.
- 8 tests ajoutés (classe `ExtraireJsonTests`).
