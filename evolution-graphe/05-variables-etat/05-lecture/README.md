# 05.05 · Lecture dans les gabarits et le routage

Étape : [05 · Variables d'état (state: et set:)](../README.md) · statut : fait

## Objectif

`{{state.nom}}` dans les textes (listes rendues en JSON) et `{"var": "state.nom"}` dans `next_if` / `skip_if_logic`.

## Travail

1. Rien de spécial si 00.02 est fait : `state` est une entrée de `ctx` comme une autre.
2. Documenter dans le README avec l'exemple `exemples/historique_erreurs.yaml`.

## Tests intermédiaires

Fichier : [`test_05_05_lecture.py`](test_05_05_lecture.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `Lecture.test_routage_sur_l_etat` | next_if lit state.fini |
| `Lecture.test_gabarit_liste` | {{state.notes}} est rendu en JSON |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 05-variables-etat/05-lecture
```

## Fini quand

- [x] tests verts
- [x] README mis à jour

## Réalisation (2026-12-22)

- Aucun code nouveau : grâce à 00.02, `state` se lit comme le résultat d'une étape, y compris dans `skip_if` et
  `transform`, où une liste reste une liste (`len({{state.notes}})`).
- README : section « `state` et `set` », avec l'exemple `exemples/historique_erreurs.yaml`.
- Cet exemple est exécuté par les tests avec un faux agent : au deuxième passage, l'agent reçoit les deux erreurs
  successives ; après un abandon, l'historique complet reste dans l'état.
- 3 tests ajoutés (classes `LectureTests` et `ExempleHistoriqueTests`).
