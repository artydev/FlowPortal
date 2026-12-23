# 07.02 · Mise à jour après chaque étape

Étape : [07 · Sauvegarde et reprise d'un lancement](../README.md) · statut : fait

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

- [x] tests verts

## Réalisation (2026-12-23)

- Au démarrage d'une étape, `current_id` et `en_cours` la désignent. Quand elle a abouti, l'état passe à la suivante,
  avant l'événement `step_done`.
- `step_num` et `visits` sont ceux d'avant l'étape : la rejouer ne compte pas deux passages pour `max_visits`.
- Une étape en erreur ou interrompue ne fait pas avancer l'état : la reprise la refait. Une erreur tolérée par
  `continue_on_error` compte comme une étape faite.
- Arrêt pendant une étape qui se termine quand même (requête HTTP) : elle est faite, elle ne sera pas renvoyée.
- Arrêt pendant une validation : le « refus » envoyé par le portail pour libérer l'attente n'est pas enregistré.
- `max_visits` atteint ou plus de 500 étapes : `current_id` est mis à null, une reprise s'arrêterait au même endroit.
- Un sous-workflow n'a pas de sauvegarde à lui : interrompu, il est rejoué depuis son début.
- 9 tests ajoutés (`tests/test_reprise.py`, classe `ApresChaqueEtapeTests`).
