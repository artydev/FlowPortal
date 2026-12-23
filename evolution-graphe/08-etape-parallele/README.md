# 08 · Étape parallel

Référence : **P5** du document « FlowPortal : évolutions vers un moteur de graphe d'orchestration LLM » · Phase 3 · robustesse · statut : fait

## Objectif

Exécuter en même temps des appels indépendants (plusieurs requêtes HTTP ou MCP, plusieurs commandes)
au lieu de les enchaîner. Chaque branche est une étape d'un seul nœud ; leurs résultats sont rangés sous
l'id de l'étape `parallel` (`{{collecte.meteo.output}}`).

## Dépend de

00 · socle (chemins imbriqués)

## Fichiers touchés

- `engine.py` (factoriser la préparation des paramètres d'une étape)
- `nodes/parallel_node.py` (nouveau) ou traitement dans engine.py
- `schema.py`
- `portal.py`, `ui/portal.html` (branches affichées côte à côte)

## Sous-étapes

| # | Sous-étape | Tests | Statut |
| --- | --- | --- | --- |
| 01 | [Exécution des branches et résultats](01-execution/README.md) | 1 | fait |
| 02 | [Exécution réellement simultanée](02-simultaneite/README.md) | 1 | fait |
| 03 | [Échec d'une branche](03-erreurs/README.md) | 2 | fait |
| 04 | [Types interdits dans une branche](04-interdits/README.md) | 3 | fait |
| 05 | [Arrêt pendant les branches](05-annulation/README.md) | 1 | fait |
| 06 | [Événements par branche](06-evenements/README.md) | 1 | fait |
| 07 | [Limite de simultanéité (max_workers)](07-max-workers/README.md) | 1 | fait |

Lancer tous les tests de l'étape :

```
python evolution-graphe/lancer_tests.py 08-etape-parallele
```

## Exemples

- [`exemples/collecte_parallele.yaml`](exemples/collecte_parallele.yaml) (commandes Linux)
- `workflows/weather-2.yaml` : dix villes interrogées en même temps

## Points d'attention

- Limites volontaires de la première version : une étape par branche ; pas de `human_approval`,
  `user_input`, `agent` ni `parallel` dans une branche (le portail n'exécute qu'un échange avec CSAgent à la fois).
- Le moteur résout les paramètres dans `_run()` (y compris le cas particulier de `transform`) : extraire
  cette préparation dans une méthode `_params(step)` réutilisée par chaque branche.

## Définition de « fini »

- [x] les 7 sous-étapes sont terminées
- [x] la suite existante passe toujours (`py -m unittest discover -s tests -p "test_*.py"`)
- [x] décision (D9) : utile, demandée par Artydev avec `weather-2.yaml` en parallèle
