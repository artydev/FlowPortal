# Rapport · Étape 08 · Étape parallel

Date : 2026-12-23 · Statut : **fait** · Branche : `claude/project-thread-3azaum` (vers `evolution-graphe`)

## En bref

Des appels indépendants s'exécutent en même temps, au lieu de s'attendre :

```yaml
- id: meteo
  type: parallel
  max_workers: 5                  # facultatif ; défaut : toutes les branches, 4 au plus
  branches:
    paris: {type: http_get, url: "https://…"}
    lyon: {type: http_get, url: "https://…"}
- id: suite
  type: log
  message: "{{meteo.paris.output}} / {{meteo.lyon.status_code}}"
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

## `weather-2.yaml` en parallèle

Les dix villes sont interrogées 5 à la fois, puis leurs dix fichiers JSON sont écrits. Avec un faux service météo qui répond en
1 s, le workflow entier prend **2,1 s, contre 10,1 s** une ville après l'autre. Un test vérifie qu'il produit exactement les mêmes
fichiers que `weather.yaml`.

Il n'appelle plus `weather-ville.yaml` : un sous-workflow est interdit dans une branche. Ce fichier reste, et se lance seul ou
comme sous-workflow. Les dix fichiers JSON réapparaissent dans l'onglet **Fichiers**.

## Choix à connaître

- **Une branche est une seule étape.** Interdits : `human_approval`, `user_input`, `agent`, `route`, `parallel`, `workflow`, `end`.
- **`skip_if`, `next`, `set`, `continue_on_error`** s'écrivent sur l'étape `parallel`. Dans une branche, c'est une erreur.
- **Arrêter** attend la fin d'une requête HTTP ou d'un appel MCP déjà parti, comme pour une étape simple.
- **Reprendre** refait toute l'étape interrompue, branches réussies comprises. Un accord est demandé si l'une a un effet de bord.
- **Graphe** : l'étape y est un seul nœud ; ses branches sont dans l'onglet Étapes.

## Vérifications

| Contrôle | Avant | Après |
| --- | --- | --- |
| `python evolution-graphe/lancer_tests.py 08-etape-parallele` | 0/10 | **10/10** |
| Suite du dépôt (`tests/test_*.py`) | 635 | **661** (26 ajoutés, 1 ignoré hors Windows) |
| Tests JavaScript (`node --test tests/js/*.test.js`) | 40/40 | **41/41** |
| `python engine.py --check` sur les 38 workflows | aucune erreur | aucune erreur |
| Étapes 00 à 07 de `lancer_tests.py` | vertes | vertes |

Au premier passage de la suite complète, un test de l'étape 07 a échoué : il demande de classer tout nouveau type d'étape pour la reprise.
`parallel` y a été ajouté, puis la suite complète a été relancée : 661 tests, aucun échec.

Vérifié aussi dans Chromium, portail lancé depuis les sources : `weather-2` (faux service météo), son résultat, et un arrêt pendant
trois branches. Aucune erreur JavaScript, aucun script resté actif.

## À essayer

1. **Windows** : la suite de tests, puis **Arrêter** pendant une étape `parallel`.
2. **`weather-2.yaml`** avec le vrai service Open-Meteo, inaccessible d'ici. S'il refuse des appels simultanés, baissez `max_workers`.
3. **Exécutable compilé**, et plusieurs branches `mcp_call` avec un vrai serveur MCP : non essayés.

## Suite

C'était la dernière étape de la feuille de route.
