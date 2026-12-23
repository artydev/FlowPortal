# Rapport · Étape 05 · Variables d'état (`state:` et `set:`)

Date : 2026-12-22 · Statut : **fait** · Branche : `claude/project-thread-oatxiu` (vers `evolution-graphe`)

## En bref

Le résultat d'une étape est remplacé à chaque passage d'une boucle. Un workflow peut maintenant déclarer des variables
qui, elles, gardent ou accumulent leurs valeurs :

```yaml
state:
  erreurs: {type: list, reduce: append}        # chaque passage ajoute un élément
  corrige: {type: boolean, default: false}
steps:
  - id: executer
    type: python
    script: tmp/broken.py
    continue_on_error: true
    set:
      erreurs: "{{executer.output}}"
      corrige: {"==": [{"var": "executer.returncode"}, 0]}
```

Elles se lisent avec `{{state.erreurs}}` dans un texte et `{"var": "state.corrige"}` dans `next_if`. Dans une boucle de
correction, CSAgent peut ainsi recevoir toutes les erreurs précédentes, et plus seulement la dernière.

| Sous-étape | Résultat | Tests |
| --- | --- | --- |
| 05.01 Déclaration | 6 types, valeur de départ vide ou `default` | 1/1 |
| 05.02 `set:` | mise à jour après l'étape, valeur convertie dans le type déclaré | 3/3 |
| 05.03 Règles de fusion | `replace` (par défaut), `append`, `add`, `merge` | 3/3 |
| 05.04 JsonLogic | une valeur peut être calculée par une règle | 1/1 |
| 05.05 Lecture | gabarits, `skip_if`, `transform`, `next_if` | 2/2 |
| 05.06 Contrôle | `--check` signale déclarations, `set:` et lectures incorrects | 5/5 |

Le code est dans un nouveau module, `etat.py`, sans dépendance externe. Un workflow sans bloc `state:` se comporte
comme avant.

## Comportements à connaître

- **Quand `set:` s'applique** : après l'étape. Une étape sautée ne l'applique pas ; une étape en erreur, seulement avec
  `continue_on_error`.
- **Plusieurs variables dans un `set:`** : toutes sont calculées sur l'état d'avant l'étape, puis rangées ensemble.
- **Valeur impossible à convertir** (« abc » pour un entier) : l'étape est en erreur et le workflow s'arrête. Avec
  `continue_on_error`, il continue avec un avertissement et aucune variable ne change.
- **Sous-workflows** : chacun a son propre état. Le parent le lit avec `{{appel.steps.state.nom}}`.
- **Console** : chaque mise à jour est affichée (`state.n = 2`).

## Vérifications

| Contrôle | Avant | Après |
| --- | --- | --- |
| `python evolution-graphe/lancer_tests.py 05-variables-etat` | 0/15 | **15/15** |
| Suite du dépôt (`tests/test_*.py`) | 507/507 | **544/544** (37 tests ajoutés, `tests/test_etat.py`) |
| Tests JavaScript (`node --test tests/js/*.test.js`) | 37/37 | 37/37 |
| `python engine.py --check` sur les workflows | aucune erreur (37) | aucune erreur (37) |
| Étapes 00 à 04 de `lancer_tests.py` | toutes OK | toutes OK |

L'exemple `exemples/historique_erreurs.yaml` est exécuté par les tests avec un **faux agent** : au deuxième passage,
l'agent reçoit bien les deux erreurs successives.

## À relire

1. **Arrêt sur une valeur impossible** : la feuille de route ne prévoyait pas ce cas. J'ai préféré une erreur visible à
   une variable fausse en silence.
2. **`append` ajoute un seul élément**, même si la valeur est une liste. LangGraph, lui, concatène les deux listes.
3. **Dictionnaire à une seule clé** : `{count: 3}` ou `{max: 5}` est lu comme une règle JsonLogic. Pour une variable
   `dict`, `--check` le refuse et propose d'écrire la donnée en texte JSON.
4. **Le nom `state` est réservé** aux seuls workflows qui ont un bloc `state:`. La feuille de route l'interdisait partout,
   ce qui aurait pu bloquer un workflow existant.
5. **Interface** : les variables n'ont pas d'affichage propre dans le portail ni dans le chat. Ce n'était pas prévu dans
   cette étape.
6. **Non essayés** : une boucle avec le vrai CSAgent, et l'exécutable compilé.

## Suite

Dans l'ordre de la feuille de route, la prochaine étape est la 06 (étape `route`, P8). L'étape 07 (sauvegarde et reprise)
s'appuiera sur cet état, qui ne contient que des valeurs enregistrables en JSON.
