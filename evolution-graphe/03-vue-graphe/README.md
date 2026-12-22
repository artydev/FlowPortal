# 03 · Vue graphe dans le portail

Référence : **P7** du document « FlowPortal : évolutions vers un moteur de graphe d'orchestration LLM » · Phase 1 · boucles fiables · statut : à faire

## Objectif

Rendre le graphe visible : un onglet **Graphe** dans le panneau d'un workflow, généré à partir du YAML,
avec les cycles mis en évidence, l'étape en cours surlignée pendant un lancement et le chemin parcouru
dans l'historique. La logique (`Portal.graph`) reste testable sans navigateur, comme le reste de `portal.py`.

## Dépend de

01 · max_visits (affichage des limites et des cycles ; la détection des cycles de 01.05 est réutilisée)

## Fichiers touchés

- `portal.py` (`graph`, enregistrement du chemin)
- `schema.py` (fonction commune de construction des arêtes)
- `engine.py` (`workflow_start` transmet `next_if`)
- `ui/portal.html` (onglet Graphe, rendu SVG)

## Sous-étapes

| # | Sous-étape | Tests | Statut |
| --- | --- | --- | --- |
| 01 | [Portal.graph(nom) : nœuds et arêtes](01-api-graphe/README.md) | 5 | à faire |
| 02 | [Cycles et limites](02-cycles/README.md) | 3 | à faire |
| 03 | [next_if transmis au démarrage](03-evenement-demarrage/README.md) | 1 | à faire |
| 04 | [Chemin parcouru enregistré dans l'historique](04-chemin-parcouru/README.md) | 1 | à faire |
| 05 | [Onglet Graphe dans ui/portal.html](05-rendu-ui/README.md) | 2 + manuel | à faire |

Lancer tous les tests de l'étape :

```
python evolution-graphe/lancer_tests.py 03-vue-graphe
```

## Définition de « fini »

- [ ] les 5 sous-étapes sont terminées
- [ ] la suite existante passe toujours (`py -m unittest discover -s tests -p "test_*.py"`)
- [ ] le rendu fonctionne hors ligne (aucune ressource externe)
- [ ] vérification manuelle faite sur `demo_routing.yaml`, `demo_autofix.yaml` et un workflow de 15 étapes ou plus
