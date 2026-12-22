# 05 · Variables d'état (state: et set:)

Référence : **P6** du document « FlowPortal : évolutions vers un moteur de graphe d'orchestration LLM » · Phase 2 · composition · statut : à faire

## Objectif

Donner au workflow un état déclaré qui survit aux passages d'une boucle : des variables typées en tête du
fichier, chacune avec sa règle de fusion (`replace`, `append`, `merge`, `add`), mises à jour par `set:` sur
n'importe quelle étape. C'est l'équivalent déclaratif des réducteurs de LangGraph. Les variables se lisent
avec `{{state.nom}}` et `{"var": "state.nom"}`.

## Dépend de

00 · socle (chemins imbriqués, rendu JSON des listes)

## Fichiers touchés

- `engine.py` (initialisation de `ctx['state']`, application de `set:`)
- `schema.py` (`TOP_KEYS`, `COMMON_KEYS`, contrôles)
- `README.md`, `REFERENCE.md`

## Sous-étapes

| # | Sous-étape | Tests | Statut |
| --- | --- | --- | --- |
| 01 | [Déclaration et valeurs initiales](01-declaration/README.md) | 1 | à faire |
| 02 | [set: avec la règle replace](02-set-replace/README.md) | 3 | à faire |
| 03 | [Règles append, add et merge](03-reducteurs/README.md) | 3 | à faire |
| 04 | [Valeurs calculées par JsonLogic](04-valeurs-jsonlogic/README.md) | 1 | à faire |
| 05 | [Lecture dans les gabarits et le routage](05-lecture/README.md) | 2 | à faire |
| 06 | [Validation par schema.py](06-schema/README.md) | 5 | à faire |

Lancer tous les tests de l'étape :

```
python evolution-graphe/lancer_tests.py 05-variables-etat
```

## Exemples

- [`exemples/historique_erreurs.yaml`](exemples/historique_erreurs.yaml)

## Définition de « fini »

- [ ] les 6 sous-étapes sont terminées
- [ ] la suite existante passe toujours (`py -m unittest discover -s tests -p "test_*.py"`)
- [ ] l'exemple de boucle de correction garde l'historique des erreurs (voir `exemples/`)
