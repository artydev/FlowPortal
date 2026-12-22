# 05.05 · Lecture dans les gabarits et le routage

Étape : [05 · Variables d'état (state: et set:)](../README.md) · statut : à faire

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

- [ ] tests verts
- [ ] README mis à jour
