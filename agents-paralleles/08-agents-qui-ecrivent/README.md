# 08 · Agents qui écrivent

Phase 3, facultative · statut : à faire · dépend de : 07 · **l'étape la plus risquée**

## Objectif

Laisser plusieurs agents modifier des fichiers sans que l'un écrase le travail de l'autre : chacun travaille dans sa copie, puis on
réunit les résultats.

## Sous-étapes

### 08.01 · Un dossier par agent

`acces: ecriture` sur la branche. L'agent est lancé dans son propre dossier : copie des fichiers utiles, ou `git worktree` si le projet
est un dépôt.

| Test prévu | Vérifie |
| --- | --- |
| deux agents modifient le même fichier | deux versions, l'original intact |

### 08.02 · Ce qu'un agent peut atteindre

Les outils de fichiers de CSAgent sont limités à son dossier, **mais pas `sh` ni `run_terminal`**. De plus, la vérification compare le
début des chemins : un agent lancé dans `copie1` peut atteindre `copie10` (`PathValidator.cs`, lu dans le code). À corriger dans
CSAgent avant cette étape, avec un accord obligatoire pour `sh`.

| Test prévu | Vérifie |
| --- | --- |
| sortie du dossier | refusée pour chaque outil de fichiers |
| `sh` | un accord est demandé |

### 08.03 · Réunir les résultats

Montrer les différences de chaque agent, puis les appliquer une par une après accord. En cas de conflit, rien n'est appliqué sans choix.

| Test prévu | Vérifie |
| --- | --- |
| fichiers différents | les deux changements sont appliqués |
| même ligne modifiée | conflit signalé, rien n'est perdu |

### 08.04 · Nettoyage et reprise

Les copies sont effacées après la réunion, et gardées si le lancement est interrompu.

## Fini quand

- [ ] deux agents corrigent deux bogues du même projet, et le résultat passe les tests
