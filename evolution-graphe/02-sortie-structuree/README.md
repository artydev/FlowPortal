# 02 · Sortie structurée de l'étape agent (output_schema)

Référence : **P2** du document « FlowPortal : évolutions vers un moteur de graphe d'orchestration LLM » · Phase 1 · boucles fiables · statut : fait

## Objectif

Faire renvoyer à l'étape `agent` un JSON vérifié, rangé dans `ctx[id]['data']`, pour router de façon fiable
avec `next_if` (`{"var": "analyse.data.urgence"}`) et lire des champs dans les gabarits
(`{{analyse.data.categorie}}`). Le code de validation va dans un module autonome `sortie_structuree.py`,
réutilisé par l'étape `route` (étape 06).

## Dépend de

00 · socle (chemins imbriqués pour les gabarits)

## Fichiers touchés

- `sortie_structuree.py` (nouveau)
- `nodes/agent_node.py`
- `schema.py`
- `README.md`, `REFERENCE.md`

## Sous-étapes

| # | Sous-étape | Tests | Statut |
| --- | --- | --- | --- |
| 01 | [Validation d'un JSON contre un schéma](01-validation/README.md) | 6 | fait |
| 02 | [Extraction du JSON d'une réponse](02-extraction/README.md) | 5 | fait |
| 03 | [Consigne ajoutée au prompt](03-consigne/README.md) | 2 | fait |
| 04 | [Intégration dans l'étape agent](04-integration-agent/README.md) | 4 | fait |
| 05 | [Relance si la réponse n'est pas conforme](05-relance/README.md) | 2 | fait |
| 06 | [Validation par schema.py](06-schema/README.md) | 3 | fait |

Lancer tous les tests de l'étape :

```
python evolution-graphe/lancer_tests.py 02-sortie-structuree
```

## Exemples

- [`exemples/demo_classement.yaml`](exemples/demo_classement.yaml)

## Points d'attention

- La validation est un **sous-ensemble** de JSON Schema (type, required, properties, enum, minimum, maximum,
  items). Si l'équipe préfère la bibliothèque `jsonschema`, seule la sous-étape 01 change (question ouverte).
- Le résultat d'un LLM varie : la relance (sous-étape 05) est limitée à une tentative pour borner le coût.

## Définition de « fini »

- [x] les 6 sous-étapes sont terminées
- [x] la suite existante passe toujours (`py -m unittest discover -s tests -p "test_*.py"`)
- [x] un workflow de démonstration `workflows/demo_classement.yaml` (voir `exemples/`)
- [x] aucune nouvelle dépendance Python (compilation Nuitka inchangée)

## Bilan (2026-12-22)

Rapport détaillé : [RAPPORT.md](RAPPORT.md). `workflows/demo_classement.yaml` a été lancé avec succès avec le vrai CSAgent.
