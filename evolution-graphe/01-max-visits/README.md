# 01 · Limite de passages par étape (max_visits)

Référence : **P1** du document « FlowPortal : évolutions vers un moteur de graphe d'orchestration LLM » · Phase 1 · boucles fiables · statut : fait

## Objectif

Borner chaque boucle étape par étape. Aujourd'hui seul `MAX_STEP_RUNS = 500` limite tout le lancement :
une boucle « corriger puis tester » avec CSAgent pourrait l'appeler environ 250 fois.
On ajoute un compteur de passages exposé dans `ctx`, `max_visits` et une sortie `on_max_visits`.

## Dépend de

00 · socle

## Fichiers touchés

- `engine.py` (`_run`, `_next_id`)
- `schema.py` (`COMMON_KEYS`, contrôles des cibles et des cycles)
- `README.md`, `REFERENCE.md` (régénéré)
- `csflow.schema.json` (régénéré)

## Sous-étapes

| # | Sous-étape | Tests | Statut |
| --- | --- | --- | --- |
| 01 | [Compteur de passages dans ctx](01-compteur/README.md) | 3 | fait |
| 02 | [Arrêt au-delà de max_visits](02-limite/README.md) | 2 | fait |
| 03 | [Sortie de secours on_max_visits](03-redirection/README.md) | 2 | fait |
| 04 | [Validation par schema.py](04-schema/README.md) | 5 | fait |
| 05 | [Alerte : étape agent dans un cycle sans limite](05-alerte-cycle-agent/README.md) | 3 | fait |

Lancer tous les tests de l'étape :

```
python evolution-graphe/lancer_tests.py 01-max-visits
```

## Exemples

- [`exemples/boucle_bornee.yaml`](exemples/boucle_bornee.yaml)

## Définition de « fini »

- [x] les 5 sous-étapes sont terminées
- [x] la suite existante passe toujours (`py -m unittest discover -s tests -p "test_*.py"`)
- [x] `csflow.schema.json` régénéré, `REFERENCE.md` complété à la main (il contient des sections non générées)
- [x] `workflows/demo_autofix.yaml` réécrit en boucle bornée (voir `exemples/`)

## Bilan (2026-12-22)

Rapport détaillé : [RAPPORT.md](RAPPORT.md).
