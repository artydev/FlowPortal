# 04 · Étape `agent` dans une branche `parallel`

Phase 2 · statut : codé et testé, reste l'essai sur le PC · dépend de : 01, 02, 03

## Objectif

Autoriser `type: agent` dans une branche. Chaque branche utilise un agent dédié, en lecture seule. Aucun nouveau mot-clé.

## Fichiers touchés

`nodes/parallel_node.py`, `nodes/agent_node.py`, `schema.py`, `friendly.py`, `REFERENCE.md`, `csflow.schema.json`

## Sous-étapes

### 04.01 · Exécuter

`agent` sort de `TYPES_EXCLUSIFS` ; `route`, `human_approval` et `user_input` y restent. La branche ouvre son agent dédié, pose sa
question, puis le ferme.

| Test prévu | Vérifie |
| --- | --- |
| trois agents de 1 s | moins de 2 s en tout, trois adresses différentes |
| synthèse | l'étape suivante lit les trois réponses |

### 04.02 · Réponses structurées

| Test prévu | Vérifie |
| --- | --- |
| `output_schema` | `{{revue.securite.data.gravite}}` se lit ; la relance se fait avec le même agent |

### 04.03 · Nombre d'agents en même temps

Trois au plus par défaut (A3), même si `max_workers` est absent. Les branches sans agent gardent leur limite actuelle.

| Test prévu | Vérifie |
| --- | --- |
| cinq agents | jamais plus de trois à la fois |

### 04.04 · Échec d'un agent

| Test prévu | Vérifie |
| --- | --- |
| un échec sur trois | les deux autres réponses sont gardées, l'étape est en erreur |
| `continue_on_error` | la synthèse a lieu et sait quel avis manque |

### 04.05 · Arrêter

| Test prévu | Vérifie |
| --- | --- |
| **Arrêter** pendant trois agents | plus aucun processus ni appel au modèle après 3 s |

### 04.06 · Contrôle avant lancement

`--check` signale en erreur `route` dans une branche, un sous-workflow avec agent (A5), et `csagent_url` dans une branche, qui
contournerait l'agent dédié. Il avertit si l'étape est dans une boucle sans `max_visits`.

| Test prévu | Vérifie |
| --- | --- |
| chaque cas | message et numéro de ligne |

Les tests existants qui vérifient que `agent` est interdit (`tests/test_parallele.py`, `08-etape-parallele/04-interdits`) sont à
mettre à jour : c'est le changement voulu.

## Réalisation

- `nodes/parallel_node.py` : `_executer_agent` ouvre l'agent dédié, `prendre` limite à `MAX_AGENTS = 3`. Tests dans
  `tests/test_agents_paralleles.py` (22).
- 04.03 : trois est un plafond, même avec un `max_workers` plus grand ; `--check` le signale. Les branches sans agent n'attendent pas.
- Ajouté au plan : une réponse coupée avant la fin est une erreur, dans une branche comme dans une étape `agent` ordinaire ; à la
  reprise, une étape interrompue dont les branches ne font que lire, agents compris, est refaite sans demander d'accord.

## Fini quand

- [x] tests verts, documentation à jour
- [ ] essai avec le vrai CSAgent et le vrai modèle, sur le PC
