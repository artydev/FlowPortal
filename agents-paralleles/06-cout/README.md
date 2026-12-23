# 06 · Coût par agent

Phase 3, facultative · statut : à faire · dépend de : 05 · **touche aussi le dépôt CSAgent**

## Objectif

Savoir ce que consomme chaque agent. Même la plus petite question envoie environ 26 000 caractères au modèle (consignes et outils de
CSAgent), et cela pour chaque agent.

## Sous-étapes

### 06.01 · CSAgent transmet sa consommation

CSAgent la calcule déjà (`OnUsage`), mais `SseObserver` ne l'envoie pas. Ajouter un événement `usage` avant `done` : aujourd'hui,
FlowPortal cesse de lire à `done`, alors que CSAgent fait ce calcul après.

| Test prévu | Vérifie |
| --- | --- |
| dépôt CSAgent | l'événement arrive avec les bons totaux |
| FlowPortal | un CSAgent plus ancien, sans cet événement, fonctionne encore |

### 06.02 · Affichage

Jetons par agent et total du lancement, dans le résultat et l'historique.

### 06.03 · Limite

Un nombre maximal de jetons par lancement : une fois atteint, plus aucun nouvel agent ne démarre.

| Test prévu | Vérifie |
| --- | --- |
| limite atteinte | les agents en cours finissent, les suivants ne partent pas, le message le dit |

## Fini quand

- [ ] le total affiché est proche de celui du fournisseur
