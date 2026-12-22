# Rapport · Étape 04 · Un workflow comme sous-graphe

Date : 2026-12-22 · Statut : **fait** · Branche : `claude/project-thread-kbf62k` (vers `evolution-graphe`)

## En bref

Un workflow peut maintenant en appeler un autre comme une étape, avec ses propres entrées :

```yaml
- id: paris
  type: workflow
  path: weather-ville.yaml        # relatif au dossier de ce fichier
  inputs: {ville: paris, latitude: "48.8566", longitude: "2.3522"}
- id: suite
  type: log
  message: "{{paris.output}} : {{paris.steps.recuperer.status_code}}"
```

`output` est le message de l'étape `end` du sous-workflow, `steps` donne le résultat de chacune de ses étapes.

| Sous-étape | Résultat | Tests |
| --- | --- | --- |
| 04.01 Appel et sortie | étape `workflow`, entrées transmises, résultats isolés de ceux du parent | 2/2 |
| 04.02 Événements | étapes de l'enfant affichées sous l'étape qui l'appelle (`paris/recuperer`) | 2/2 |
| 04.03 Erreurs | l'erreur de l'enfant devient celle de l'étape ; `continue_on_error` s'applique | 2/2 |
| 04.04 Garde-fous | appel circulaire, plus de 3 niveaux ou fichier absent : refusés avec un message clair | 3/3 |
| 04.05 Arrêt | **Arrêter** interrompt aussi le sous-workflow | 1/1 |
| 04.06 Contrôle | `--check` ouvre les sous-workflows et signale les problèmes avant l'exécution | 3/3 |

## Workflow découpé

`weather-2.yaml` répétait dix fois les deux mêmes étapes, une fois par ville. Il appelle maintenant dix fois
`weather-ville.yaml` et passe de 298 à 199 lignes. Un test vérifie, avec de fausses réponses météo, qu'il produit
exactement les mêmes fichiers que `weather.yaml`, resté inchangé.

La feuille de route proposait la lecture des mails Outlook. Je ne l'ai pas découpée : elle demande Windows et Outlook, et
je n'aurais pas pu la tester.

## Dans l'interface

- **Portail et chat** : les étapes du sous-workflow apparaissent en retrait pendant le lancement ; le portail les garde
  aussi dans le résultat. Une validation ou une saisie demandée par le sous-workflow s'affiche normalement.
- **Cartes** : les étiquettes (IA, humain, MCP) et les prérequis tiennent compte des sous-workflows. S'il manque un
  fichier, la carte le dit et le lancement est bloqué.
- **Graphe** : un sous-workflow y est une seule étape ; son contenu n'est pas dessiné.

## Problèmes évités en chemin

- **Bac à sable** : un brouillon écrit depuis le chat aurait pu écrire partout s'il était appelé par un autre
  workflow. Il garde ses restrictions.
- **Serveur MCP** : un workflow dont un sous-workflow attend une réponse humaine est refusé, comme s'il l'attendait
  lui-même.
- **Connexions MCP** : la fin d'un sous-workflow ne coupe plus celles de son parent.
- **Bandeau d'erreur** : il nomme l'échec qui a arrêté le lancement, et non un échec antérieur toléré.

## Vérifications

| Contrôle | Avant | Après |
| --- | --- | --- |
| `python evolution-graphe/lancer_tests.py 04-sous-workflow` | 0/13 | **13/13** |
| Suite du dépôt (`tests/test_*.py`) | 469/469 | **507/507** (38 tests ajoutés) |
| Tests JavaScript (`node --test tests/js/*.test.js`) | 35/35 | **37/37** (2 tests ajoutés) |
| `python engine.py --check` sur les workflows | aucune erreur (36) | aucune erreur (37) |
| Étapes 00 à 03 de `lancer_tests.py` | 61/61 | identiques |

Vérifié aussi dans Chromium, application lancée depuis les sources : un workflow d'essai à deux niveaux avec validation
humaine, échec toléré et échec bloquant, dans le portail, le chat et l'interface classique. Aucune erreur JavaScript.

## À relire

1. **Décision D6** : 3 niveaux de sous-workflows au plus (`MAX_PROFONDEUR`), valeur proposée, à confirmer par l'équipe.
2. **`path` sans variable** : `path: "{{x}}.yaml"` est refusé, pour que la réponse d'un LLM ne puisse pas choisir le fichier
   exécuté. Pour choisir, déclarez deux étapes et routez avec `next_if`.
3. **`weather-2.yaml`** : à lancer une fois avec le vrai service météo, inaccessible d'ici.
4. **Onglet Fichiers** : il ne liste que les chemins sans variable. Les dix fichiers JSON de `weather-2` n'y figurent
   donc plus, car leur nom dépend de la ville ; ils sont bien écrits.
5. **`{{run_id}}`** est propre à chaque workflow. Pour partager un dossier de sortie, passez-le dans `inputs`.
6. **Limite de 500 étapes** : elle s'applique à chaque workflow séparément, pas au total.
7. **Exécutable compilé** et **vrai CSAgent dans un sous-workflow** : non essayés.

## Suite

Dans l'ordre de la feuille de route, la prochaine étape est la 05 (variables d'état, P6).
