# 00 · Socle commun

Référence : **prérequis** du document « FlowPortal : évolutions vers un moteur de graphe d'orchestration LLM » · Phase 0 · statut : fait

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
| 01 | [Tests de non-régression du moteur actuel](01-non-regression/README.md) | 4 | fait |
| 02 | [Gabarits sur des chemins imbriqués](02-chemins-imbriques/README.md) | 5 | fait |
| 03 | [run() renvoie un résultat](03-resultat-run/README.md) | 3 | fait |

Lancer tous les tests de l'étape :

```
python evolution-graphe/lancer_tests.py 00-socle
```

## Définition de « fini »

- [x] les 3 sous-étapes sont terminées
- [x] la suite existante passe toujours (`py -m unittest discover -s tests -p "test_*.py"`)
- [x] aucun workflow de `workflows/` ne change de comportement (`python engine.py --check` sur chacun)

## Bilan (2026-12-21)

Rapport détaillé : [RAPPORT.md](RAPPORT.md).


- `lancer_tests.py 00-socle` : 12/12 (départ : 6/12).
- Suite existante : 403/403 (386 au départ + 17 tests ajoutés à `tests/test_engine.py` :
  4 de non-régression, 6 pour les chemins imbriqués, 7 pour le résultat de `run()`).
- `python engine.py --check` sans erreur sur les 35 workflows de `workflows/`. Aucun d'eux n'utilise
  de chemin à deux niveaux ni `{{x.value}}` : le seul changement visible de 00.02 (dict ou liste
  rendu en JSON dans un texte) ne les concerne pas.
- Aucune régression dans les étapes 01 à 08 (mêmes compteurs qu'au départ).
