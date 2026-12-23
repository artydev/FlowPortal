# Rapport · Étape 08 · Étape parallel

Date : 2026-12-23 · Statut : **fait** · Vers `evolution-graphe`, en deux temps : l'étape `parallel`, puis les sous-workflows dans
ses branches

## En bref

Des tâches indépendantes s'exécutent en même temps, au lieu de s'attendre. Chaque branche est une étape simple **ou un
sous-workflow** :

```yaml
- id: meteo
  type: parallel
  max_workers: 5                  # facultatif ; défaut : toutes les branches, 4 au plus
  branches:
    paris: {type: workflow, path: weather-ville.yaml, inputs: {ville: paris, latitude: "48.8566", longitude: "2.3522"}}
    cuvergnon: {type: workflow, path: weather-ville.yaml, inputs: {ville: cuvergnon, latitude: "49.17432", longitude: "2.98942"}}
    bordeaux: {type: workflow, path: weather-ville.yaml, inputs: {ville: bordeaux, latitude: "44.84124", longitude: "-0.58046"}}
    lyon: {type: workflow, path: weather-ville.yaml, inputs: {ville: lyon, latitude: "45.74906", longitude: "4.84789"}}
    lille: {type: workflow, path: weather-ville.yaml, inputs: {ville: lille, latitude: "50.63391", longitude: "3.05512"}}
    marseille: {type: workflow, path: weather-ville.yaml, inputs: {ville: marseille, latitude: "43.29695", longitude: "5.38107"}}
    nantes: {type: workflow, path: weather-ville.yaml, inputs: {ville: nantes, latitude: "47.21837", longitude: "-1.55362"}}
    limoges: {type: workflow, path: weather-ville.yaml, inputs: {ville: limoges, latitude: "45.8315", longitude: "1.2578"}}
    strasbourg: {type: workflow, path: weather-ville.yaml, inputs: {ville: strasbourg, latitude: "48.5734", longitude: "7.7521"}}
    valenciennes: {type: workflow, path: weather-ville.yaml, inputs: {ville: valenciennes, latitude: "50.3592", longitude: "3.5250"}}
- id: suite
  type: log
  message: "{{meteo.paris.output}} / {{meteo.lyon.output}}"
```

| Sous-étape | Résultat | Tests |
| --- | --- | --- |
| 08.01 Exécution | un résultat complet par branche, sous l'id de l'étape | 1/1 |
| 08.02 Simultanéité | les branches s'exécutent vraiment en même temps | 1/1 |
| 08.03 Échecs | les autres branches vont au bout ; l'étape dit lesquelles ont échoué | 2/2 |
| 08.04 Interdits | `--check` refuse ce qui attend un humain ou CSAgent | 3/3 |
| 08.05 Arrêt | **Arrêter** tue les scripts et commandes en cours | 1/1 |
| 08.06 Événements | branches affichées côte à côte dans le portail | 1/1 |
| 08.07 `max_workers` | nombre de branches en même temps | 1/1 |
| Ajout : sous-workflows | une branche peut appeler un autre workflow | 10 tests dans `tests/test_parallele.py` |

## Sous-workflows dans les branches

La feuille de route les interdisait. Ils ont été ajoutés à la demande d'Artydev.

- **Usage** : enchaîner plusieurs étapes dans une branche, et réutiliser un même fichier avec des `inputs` différents.
- **Résultats** : `{{meteo.paris.output}}` est le message de l'étape `end` du sous-workflow ;
  `{{meteo.paris.steps.recuperer.status_code}}` lit une de ses étapes.
- **Condition** : le sous-workflow ne contient, à aucun niveau, d'étape `human_approval`, `user_input`, `agent` ou `route`, car
  l'humain et CSAgent ne traitent qu'une demande à la fois. `--check` le contrôle, et le moteur le revérifie avant de lancer la branche.
- **Portail** : les étapes de chaque sous-workflow sont dans la colonne de leur branche.
- **Terminal** : chaque ligne est précédée de sa branche, par exemple `[meteo/paris]` (nouveau module `console.py`).

## `weather-2.yaml` en parallèle

Il appelle `weather-ville.yaml` pour dix villes, 5 à la fois. Chaque sous-workflow interroge le service météo puis écrit le fichier
JSON de sa ville. Avec un faux service météo qui répond en 1 s :

| Version | Durée |
| --- | --- |
| une ville après l'autre (branches HTTP, `max_workers: 1`) | 10,1 s |
| sous-workflows en parallèle, 5 à la fois | **2,2 s** |

Un test vérifie qu'il produit exactement les mêmes fichiers que `weather.yaml`.

## Choix à connaître

- **Interdits dans une branche** : `human_approval`, `user_input`, `agent`, `route`, `parallel`, `end`.
- **`skip_if`, `next`, `set`, `continue_on_error`** s'écrivent sur l'étape `parallel`. Dans une branche, c'est une erreur.
- **Arrêter** interrompt toutes les branches, sous-workflows compris, mais attend la fin d'une requête HTTP ou d'un appel MCP déjà
  parti, comme pour une étape simple.
- **Reprendre** refait toute l'étape interrompue, branches réussies comprises. Un accord est demandé si l'une a un effet de bord :
  c'est le cas de `weather-2.yaml`, car `weather-ville.yaml` écrit un fichier.
- **Graphe** : l'étape y est un seul nœud ; ses branches sont dans l'onglet Étapes.
- **Onglet Fichiers** : il ne liste pas les dix fichiers JSON, car leur nom dépend d'une variable (limite connue de l'étape 04).

## Vérifications

| Contrôle | Avant | Après |
| --- | --- | --- |
| `python evolution-graphe/lancer_tests.py 08-etape-parallele` | 0/10 | **10/10** |
| Suite du dépôt (`tests/test_*.py`) | 635 | **671**, aucun échec (36 ajoutés, dont 10 pour les sous-workflows ; 1 ignoré hors Windows) |
| Tests JavaScript (`node --test tests/js/*.test.js`) | 40/40 | **41/41** |
| `python engine.py --check` sur les 38 workflows | aucune erreur | aucune erreur |
| Étapes 00 à 07 de `lancer_tests.py` | vertes | vertes |

Vérifié aussi dans Chromium, portail lancé depuis les sources : `weather-2` (faux service météo), et un arrêt pendant deux
sous-workflows en parallèle. Aucune erreur JavaScript, aucun script resté actif.

## À essayer

1. **Windows** : la suite de tests, puis **Arrêter** pendant une étape `parallel`.
2. **`weather-2.yaml`** avec le vrai service Open-Meteo, inaccessible d'ici. S'il refuse des appels simultanés, baissez `max_workers`.
3. **Exécutable compilé**, et plusieurs branches `mcp_call` avec un vrai serveur MCP : non essayés.

## Suite

C'était la dernière étape de la feuille de route.
