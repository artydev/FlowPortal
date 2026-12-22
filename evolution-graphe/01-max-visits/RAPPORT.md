# Rapport · Étape 01 · Limite de passages par étape (max_visits)

Date : 2026-12-22 · Statut : **fait** · Branche : `claude/project-thread-7bgl62` (vers `evolution-graphe`)

## En bref

Une boucle se borne maintenant étape par étape. Avant, seule la limite globale de 500 étapes
l'arrêtait : une boucle « corriger puis tester » pouvait appeler CSAgent environ 250 fois.

```yaml
- id: corriger
  type: agent
  max_visits: 3            # 3 passages au plus
  on_max_visits: abandon   # au passage de trop, aller ici (sinon arrêt en erreur)
  prompt: "Corrige : {{tester.output}}"
  next: tester
```

Un workflow qui n'utilise pas ces mots-clés se déroule comme avant.

| Sous-étape | Résultat | Tests |
| --- | --- | --- |
| 01.01 Compteur de passages | `{{corriger.visits}}` et `{"var": "corriger.visits"}` | 3/3 |
| 01.02 Arrêt au-delà de `max_visits` | erreur qui nomme l'étape | 2/2 |
| 01.03 Sortie de secours `on_max_visits` | va à l'étape indiquée, sans erreur | 2/2 |
| 01.04 Validation par `schema.py` | valeurs et cibles contrôlées par `--check` | 5/5 |
| 01.05 Alerte de boucle sans limite | avertissement pour une étape `agent` | 3/3 |

## Comportement du moteur (01.01 à 01.03)

- Chaque passage sur une étape est compté, y compris quand `skip_if` la fait ignorer.
- Avec `max_visits: 3`, l'étape s'exécute 3 fois. La 4e arrivée ne l'exécute pas et n'est pas comptée :
  `visits` reste à 3 et `output` garde le dernier résultat.
- Sans `on_max_visits`, le workflow s'arrête en erreur : « étape « corriger » : max_visits (3) atteint ».
- Avec `on_max_visits`, il continue à l'étape indiquée. Le portail affiche l'étape bornée comme
  ignorée, avec la raison.
- Dans l'étape elle-même, `{{corriger.visits}}` donne les passages déjà terminés (vide au premier).
- La limite globale de 500 étapes reste en place.

## Contrôles de `--check` (01.04 et 01.05)

| Cas | Niveau |
| --- | --- |
| `max_visits` n'est pas un entier ≥ 1 | erreur |
| `on_max_visits` vise une étape inexistante, ou l'étape elle-même | erreur |
| `on_max_visits` sans `max_visits` | avertissement |
| étape `agent` dans une boucle que rien ne limite | avertissement |

L'alerte de boucle tient compte de toute la boucle : si une autre étape porte `max_visits`, il n'y a
pas d'avertissement. Les fonctions `aretes()` et `cycles()` de `schema.py` serviront à la vue graphe
(étape 03).

## Démo et documentation

- `workflows/demo_autofix.yaml` est maintenant une vraie boucle : exécuter, corriger, réexécuter,
  avec 3 corrections au plus puis abandon. Avant, il n'y avait qu'une seule tentative.
- `README.md`, `CSFLOW_LLM_GUIDE.md` et `REFERENCE.md` décrivent les deux mots-clés ;
  `csflow.schema.json` est régénéré (autocomplétion VS Code).
- `REFERENCE.md` est complété à la main : le régénérer effacerait ses sections écrites à la main
  (client MCP, mode MCP).

## Vérifications

| Contrôle | Avant | Après |
| --- | --- | --- |
| `python evolution-graphe/lancer_tests.py 01-max-visits` | 2/15 | **15/15** |
| Suite du dépôt (`tests/test_*.py`) | 403/403 | **421/421** (18 tests ajoutés) |
| Tests JavaScript (`node --test tests/js/core.test.js`) | non relevé | 24/24 |
| `python engine.py --check` sur les 35 workflows | aucune erreur | aucune erreur, aucune alerte de boucle |
| Étapes 00 et 02 à 08 de `lancer_tests.py` | 12, 1, 1, 0, 0, 0, 1, 0 verts | identiques |

`demo_autofix.yaml` est testé avec un faux agent, dans les deux cas (réparé au 2e passage, abandon après
3 corrections). Il n'a **pas** été lancé avec un vrai CSAgent, et l'affichage du portail n'a pas été
vérifié dans un navigateur.

## À relire

1. **Décision D2** : la boucle sans limite donne un avertissement, pas une erreur. C'est le choix retenu
   par défaut, à confirmer par l'équipe.
2. **Démo en échec** : après 3 corrections sans succès, `demo_autofix` se termine sur l'étape
   « Abandon », donc avec le statut « terminé ». Retirer `on_max_visits` donnerait un statut « erreur ».
3. **Historique du portail** : il garde un seul état par étape. Une étape bornée qui a réussi 3 fois
   puis a été refusée y apparaît comme ignorée ; si c'est un `file_write`, son fichier n'est pas dans la
   liste des fichiers produits. L'étape 03.04 (chemin parcouru) est l'occasion de l'améliorer.

## Suite

L'étape 02 (sortie structurée, P2) dépend seulement de 00. L'étape 03 (vue graphe, P7) est débloquée.
