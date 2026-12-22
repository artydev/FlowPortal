# 03.01 · Portal.graph(nom) : nœuds et arêtes

Étape : [03 · Vue graphe dans le portail](../README.md) · statut : à faire

## Objectif

Une fonction pure qui renvoie `{nodes, edges, cycles}` à partir du YAML d'un workflow.

## Travail

1. Factoriser dans `schema.py` une fonction `aretes(steps)` utilisée par `--check` (01.05) et par le portail.
2. Nœud : `{id, type, label, shape}` ; `shape` = `decision` (human_approval, étape avec next_if), `end`, sinon `step`.
3. Arête : `{from, to, kind, label}` ; `kind` parmi `sequence` (ordre implicite), `next`, `condition` (une par branche de next_if, libellé = règle résumée, « sinon » pour le défaut), `approve`, `reject`.
4. Workflow inconnu : `PortalError` (comme les autres méthodes).

## Tests intermédiaires

Fichier : [`test_03_01_api_graphe.py`](test_03_01_api_graphe.py) (5 tests).

| Test | Vérifie |
| --- | --- |
| `ApiGraphe.test_noeuds_dans_l_ordre` | les nœuds suivent l'ordre du YAML |
| `ApiGraphe.test_formes` | human_approval et next_if sont des décisions, end est une fin |
| `ApiGraphe.test_aretes_lineaire` | sequence, approve, reject et next sont produits |
| `ApiGraphe.test_aretes_conditionnelles` | chaque branche de next_if donne une arête condition, le défaut est libellé sinon |
| `ApiGraphe.test_workflow_inconnu` | un workflow inconnu lève PortalError |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 03-vue-graphe/01-api-graphe
```

## Fini quand

- [ ] tests verts
