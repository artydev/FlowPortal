# 00 · Socle commun

Référence : **prérequis** du document « FlowPortal : évolutions vers un moteur de graphe d'orchestration LLM » · Phase 0 · statut : à faire

## Objectif

Préparer le moteur aux évolutions suivantes sans rien changer pour les workflows existants :
figer le comportement actuel par des tests de non-régression, permettre aux gabarits `{{…}}`
de lire des chemins imbriqués, et faire renvoyer un résultat à `WorkflowEngine.run()`.
Ces deux changements servent P2, P3, P5 et P6.

## Dépend de

aucune étape

## Fichiers touchés

- `engine.py` (`_raw_value`, `resolve`, `run`, `_run`)
- `tests/test_engine.py` (non-régression)

## Sous-étapes

| # | Sous-étape | Tests | Statut |
| --- | --- | --- | --- |
| 01 | [Tests de non-régression du moteur actuel](01-non-regression/README.md) | 4 | à faire |
| 02 | [Gabarits sur des chemins imbriqués](02-chemins-imbriques/README.md) | 5 | à faire |
| 03 | [run() renvoie un résultat](03-resultat-run/README.md) | 3 | à faire |

Lancer tous les tests de l'étape :

```
python evolution-graphe/lancer_tests.py 00-socle
```

## Définition de « fini »

- [ ] les 3 sous-étapes sont terminées
- [ ] la suite existante passe toujours (`py -m unittest discover -s tests -p "test_*.py"`)
- [ ] aucun workflow de `workflows/` ne change de comportement (`python engine.py --check` sur chacun)
