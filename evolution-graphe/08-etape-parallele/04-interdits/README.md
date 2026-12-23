# 08.04 · Types interdits dans une branche

Étape : [08 · Étape parallel](../README.md) · statut : fait

## Objectif

`--check` refuse dans une branche les types qui attendent un humain ou CSAgent, et l'imbrication de `parallel`.

## Travail

1. Erreur pour `human_approval`, `user_input`, `agent`, `route`, `parallel`, `workflow` dans `branches` (message : « branche a : type X interdit »).
2. Erreur si `branches` est vide ou n'est pas un dictionnaire.
3. Contrôler les clés de chaque branche avec les règles du type concerné.

## Tests intermédiaires

Fichier : [`test_08_04_interdits.py`](test_08_04_interdits.py) (3 tests).

| Test | Vérifie |
| --- | --- |
| `Interdits.test_valide` | des branches autorisées ne donnent pas d'erreur |
| `Interdits.test_types_interdits` | human_approval, user_input, agent et parallel sont refusés |
| `Interdits.test_branches_vides` | branches vide est une erreur |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 08-etape-parallele/04-interdits
```

## Fini quand

- [x] tests verts
- [x] documentation régénérée

## Réalisation (2026-12-23)

- `end` est interdit aussi : il terminerait le workflow. Liste : `TYPES_INTERDITS` dans `nodes/parallel_node.py`.
- `skip_if`, `next`, `set`, `continue_on_error`… dans une branche : erreur, car les ignorer en silence serait trompeur.
- Nom de branche : lisible dans un gabarit, et ni `output`, ni `status`, ni `returncode`, ni `visits`.
- Avertissement quand une branche lit le résultat d'une autre.
- Étiquettes et prérequis des cartes, bac à sable, liste des fichiers écrits et règles de reprise tiennent compte des branches.
- Documentation, `csflow.schema.json` et messages de `friendly.py` à jour. Tests : classe `ControleTests`.

## Complément : sous-workflows dans les branches (2026-12-23)

- `workflow` n'est plus interdit, à la demande d'Artydev. Le sous-workflow ne doit contenir, à aucun niveau, d'étape
  `human_approval`, `user_input`, `agent` ou `route` (`schema.refus_branche`). Contrôlé par `--check`, puis de nouveau à l'exécution.
- Voir « Sous-workflows dans les branches » dans le [rapport](../RAPPORT.md).
