# 02 · Un CSAgent par agent

Phase 1 · statut : codé et testé, reste l'essai sur le PC · dépend de : 00

## Objectif

Démarrer un CSAgent neuf pour une tâche, s'en servir, l'arrêter, sans jamais en laisser traîner. Invisible pour l'utilisateur : rien ne
change encore dans le YAML.

## Fichiers touchés

`csagent_worker.py` (partie commune extraite de `AgentWorker`), `agents_dedies.py` (nouveau)

## Sous-étapes

### 02.01 · Démarrer et arrêter

`with agent_dedie(dossier) as agent:` lance `csagent --api` sur un port libre avec une clé neuve, attend qu'il réponde, puis
l'arrête. Le CSAgent principal du portail ne change pas.

| Test prévu | Vérifie |
| --- | --- |
| cycle complet | il répond pendant le bloc ; après, plus de processus |
| erreur dans le bloc | il est quand même arrêté |

### 02.02 · Mémoire et journal à part

Une mémoire neuve par agent, effacée à la fin ; un journal par agent, gardé en cas d'échec. Son nom ne doit pas suivre le motif
`csflow_worker_…`, sinon le nettoyage du CSAgent principal pourrait l'effacer pendant qu'il sert.

| Test prévu | Vérifie |
| --- | --- |
| deux agents | chacun a son dossier ; aucun ne voit l'autre |
| nettoyage | mémoire effacée ; journal gardé seulement après un échec |

### 02.03 · Aucun processus oublié

Arrêt du portail, plantage : `csagent.pid` ne retient qu'un numéro, il en faut un par agent. Au démarrage, FlowPortal arrête ceux
qu'un plantage a laissés, sans toucher à ceux d'une autre fenêtre.

| Test prévu | Vérifie |
| --- | --- |
| fermeture | tous les agents s'arrêtent avec le portail |
| après un plantage | les restes sont arrêtés au démarrage suivant |
| autre fenêtre | ses agents ne sont pas touchés |

### 02.04 · Échec de démarrage

Programme introuvable, clé du modèle absente, démarrage trop long : un message clair, avec la fin du journal. Avec `CSAGENT_URL`,
FlowPortal ne lance pas le CSAgent principal, mais peut lancer des agents dédiés s'il trouve le programme.

| Test prévu | Vérifie |
| --- | --- |
| programme absent | message qui dit quoi faire |
| arrêt au démarrage | la raison vient du journal |

### 02.05 · Arrêt pendant le démarrage

| Test prévu | Vérifie |
| --- | --- |
| **Arrêter** avant que l'agent réponde | plus de processus en moins de 3 s |

## Réalisation

- `agents_dedies.py` : `agent_dedie()`, `fermer()`, `nettoyer()` ; tests dans `tests/test_agents_dedies.py` (23).
- Le bloc reçoit un objet (`agent.url`, `agent.cle`) et non un couple : l'étape 04 pourra écrire `agent.echec = True` pour garder
  le journal quand le modèle répond par une erreur.
- Tout est rangé dans `tmp/agents/`, déjà ignoré par git.
- 02.04, clé du modèle absente : le vrai CSAgent démarre quand même et refuse la question (« API Key not set. »). Le message
  arrive donc à la question, pas au démarrage.

## Fini quand

- [x] tests verts
- [ ] essai avec le vrai CSAgent sous Windows (arrêt et plantage compris) : `essai_agent_dedie.py`
