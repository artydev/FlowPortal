# 04.06 · Validation par schema.py

Étape : [04 · Étape workflow : un workflow comme sous-graphe](../README.md) · statut : fait

## Objectif

`--check` connaît le type `workflow`, exige `path` et contrôle `inputs`.

## Travail

1. `path` obligatoire (déclaré dans `@register`).
2. `inputs` doit être un dictionnaire.
3. Optionnel : `schema.check_file(chemin)` qui ouvre les sous-workflows et signale un fichier absent ou un appel circulaire avant l'exécution.

## Tests intermédiaires

Fichier : [`test_04_06_schema.py`](test_04_06_schema.py) (3 tests).

| Test | Vérifie |
| --- | --- |
| `Schema.test_type_connu` | le type workflow est connu |
| `Schema.test_path_obligatoire` | path est obligatoire |
| `Schema.test_inputs_dictionnaire` | inputs doit être un dictionnaire |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 04-sous-workflow/06-schema
```

## Fini quand

- [x] tests verts
- [x] documentation régénérée

## Réalisation (2026-12-22)

- `check()` (texte seul) : `path` obligatoire, sans `{{variable}}` ; `inputs` est un dictionnaire. Interdire les variables
  dans `path` garde la règle D1 : la réponse d'un LLM ne peut pas choisir un fichier à exécuter.
- `check_file(chemin)` ouvre aussi les sous-workflows. Erreurs : fichier absent ou illisible, appel circulaire, trop de
  niveaux, erreur dans un sous-workflow. Avertissements : entrée non déclarée, sous-workflow qui appelle CSAgent dans une
  boucle sans limite. `engine.py --check` et le serveur MCP l'utilisent.
- Portail : enregistrer un parent avant son enfant reste possible (simple avertissement) ; sa carte indique le fichier
  manquant et le lancement est bloqué. Les étiquettes (IA, humain, MCP) et les prérequis comptent les sous-workflows.
- Serveur MCP : un workflow dont un sous-workflow demande une validation ou une saisie est refusé, comme s'il la
  demandait lui-même.
- `REFERENCE.md` complété à la main, `csflow.schema.json` régénéré, README et guide LLM à jour. Le guide disait que les
  sous-workflows n'existaient pas ; c'est corrigé, ainsi que dans `skills/csflow-create-workflow.md`.
- L'exemple `exemples/parent.yaml` appelait un `inventaire.yaml` absent : il est ajouté.
- 9 tests ajoutés, dont la comparaison des fichiers produits par `weather.yaml` et `weather-2.yaml`.
