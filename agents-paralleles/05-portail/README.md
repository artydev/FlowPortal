# 05 · Suivi dans le portail et exemple complet

Phase 2 · statut : codé et testé, reste l'essai sur le PC · dépend de : 04

## Objectif

Voir ce que fait chaque agent pendant qu'il travaille, et livrer un workflow prêt à l'emploi.

## Fichiers touchés

`nodes/parallel_node.py`, `ui/core.js`, `ui/workflow-panel.js`, `portal.py`, `mcp_server.py`, `workflows/revue_parallele.yaml`

## Sous-étapes

### 05.01 · Événements de chaque branche

Aujourd'hui, une branche n'a pas de rappel vers l'interface : ses réflexions vont dans la console. Les faire passer par la file
d'attente du moteur, comme pour les sous-workflows, avec l'id `revue/securite`.

| Test prévu | Vérifie |
| --- | --- |
| trois agents | chaque réflexion porte le nom de sa branche ; tout vient du fil du moteur |

### 05.02 · Affichage

Dans la colonne de chaque branche : la dernière réflexion ou l'outil en cours, sur une ligne.

| Test prévu | Vérifie |
| --- | --- |
| JavaScript | une réflexion ne change que sa branche |
| Chromium | trois colonnes qui avancent, sans erreur JavaScript |

### 05.03 · Mode MCP

`csflow_status` donne une seule « dernière réflexion » : en donner une par branche.

| Test prévu | Vérifie |
| --- | --- |
| état demandé pendant l'étape | une réflexion par branche en cours |

### 05.04 · Exemple et documentation

`workflows/revue_parallele.yaml` : trois relecteurs (sécurité, performance, lisibilité), puis une synthèse. Un guide d'une page explique
quand utiliser des agents en parallèle, et qu'un agent de branche ne connaît que son `prompt`.

## Réalisation

- 05.01 : `situer` dans `nodes/parallel_node.py`. Tests : `SuiviTests` dans `tests/test_agents_paralleles.py` (6, avec 05.03).
- 05.02 : `nextActivity` et `currentActivity` dans `ui/core.js`. **Deux lignes au lieu d'une** : CSAgent envoie la réflexion et l'outil au
  même instant, l'outil cachait donc toujours la réflexion. Ajouté au plan : le chat, l'interface classique et les étapes `agent` ordinaires.
- 05.03 : `last_thought` dans chaque étape en cours ; `agent_last_thought` est gardé.
- 05.04 : `workflows/revue_parallele.yaml` et [le guide](../../docs/agents-paralleles.md).
- `portal.py` n'a pas changé : l'historique garde la réponse de chaque agent, pas ses réflexions.

## Fini quand

- [ ] `revue_parallele.yaml` donne une synthèse utile sur un vrai fichier
- [ ] **c'est la première version complète** : décider ici de la phase 3
