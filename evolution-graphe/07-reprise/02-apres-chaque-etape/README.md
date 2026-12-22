# 07.02 · Mise à jour après chaque étape

Étape : [07 · Sauvegarde et reprise d'un lancement](../README.md) · statut : à faire

## Objectif

L'état est réécrit après chaque étape, avant l'événement `step_done` : un plantage pendant l'étape suivante ne perd rien.

## Travail

1. Écrire juste après `self.ctx[sid] = result` et le calcul de l'étape suivante.
2. Écrire aussi `en_cours` au démarrage d'une étape (pour 06).

## Tests intermédiaires

Fichier : [`test_07_02_apres_chaque_etape.py`](test_07_02_apres_chaque_etape.py) (1 tests).

| Test | Vérifie |
| --- | --- |
| `ApresChaqueEtape.test_etat_a_jour_au_demarrage_de_b` | au démarrage de b, l'état indique b comme étape courante et contient a |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 07-reprise/02-apres-chaque-etape
```

## Fini quand

- [ ] tests verts
