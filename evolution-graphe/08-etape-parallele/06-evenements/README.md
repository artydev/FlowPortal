# 08.06 · Événements par branche

Étape : [08 · Étape parallel](../README.md) · statut : fait

## Objectif

Chaque branche émet `step_start` / `step_done` avec l'id `collecte/<branche>`, pour l'affichage côte à côte.

## Travail

1. Envelopper le rappel d'événements de chaque branche (comme 04.02).
2. Le portail affiche les branches sous l'étape `parallel`.

## Tests intermédiaires

Fichier : [`test_08_06_evenements.py`](test_08_06_evenements.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `Evenements.test_ids_de_branches` | les branches émettent step_start et step_done préfixés |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 08-etape-parallele/06-evenements
```

## Fini quand

- [x] tests verts
- [x] affichage vérifié dans le portail

## Réalisation (2026-12-23)

- Nouvel événement `branches_start`, puis `step_start` / `step_done` / `step_error` avec l'id `collecte/<branche>` et `parent`.
- Tous les événements partent du fil du moteur : l'interface et l'historique n'en reçoivent jamais deux à la fois.
- Portail : branches côte à côte pendant le lancement, sous l'étape dans le résultat. Après un arrêt, tout ce qui était en cours
  est marqué arrêté. Vérifié dans Chromium.
- Tests : classe `EvenementsTests`, et 1 test JavaScript.
