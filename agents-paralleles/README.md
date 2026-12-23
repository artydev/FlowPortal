# Agents en parallèle : étude et feuille de route

Date : 2026-12-23 · Statut : **étude, étapes 00 à 02 terminées, étape 03 prête, à essayer sur le PC** · Fait suite à l'étape 08 de
[`evolution-graphe/`](../evolution-graphe/AVANCEMENT.md)

## En bref

**C'est faisable, à condition de donner à chaque agent son propre processus CSAgent.** Un prototype jetable l'a montré : trois agents
ont travaillé en même temps dans une étape `parallel`, puis un quatrième a réuni leurs réponses.

Un seul CSAgent accepte plusieurs demandes à la fois, mais il les mélange : un accord donné à un agent peut autoriser l'action d'un
autre. La première version se limite donc à des agents **en lecture seule**, qui n'ont aucun accord à demander.

Ce que l'on pourra écrire à la fin de l'étape 05 :

```yaml
steps:
  - id: revue
    type: parallel
    max_workers: 3
    branches:
      securite:    {type: agent, prompt: "Relis {{fichier}} : failles de sécurité."}
      performance: {type: agent, prompt: "Relis {{fichier}} : lenteurs."}
      lisibilite:  {type: agent, prompt: "Relis {{fichier}} : clarté du code."}
  - id: synthese
    type: agent
    prompt: |
      Réunis ces trois avis, du plus grave au moins grave.
      Sécurité : {{revue.securite.output}}
      Performance : {{revue.performance.output}}
      Lisibilité : {{revue.lisibilite.output}}
```

## Ce que l'étude a montré

Essais faits sous Linux avec le vrai CSAgent (dépôt `artydev/CSAgent`, version `44e7a2a`, compilé en exécutable natif) et un **faux
modèle** qui répond en 2 s. L'[essai sur le PC](00-essai-pc/RAPPORT.md), avec le vrai modèle sous Windows, confirme le gain : trois agents
répondent en 2,6 s ensemble, contre 6,7 s l'un après l'autre.

### Un CSAgent partagé, ou un CSAgent par agent

| Question | Un seul CSAgent partagé | Un CSAgent par agent |
| --- | --- | --- |
| Travaillent-ils en même temps ? | oui (3 agents : 2,0 s) | oui (4 agents : 2,0 s) |
| J'approuve la demande de l'agent U | **c'est le fichier de l'agent V qui est écrit**, et U reste bloqué | le fichier de U est écrit |
| Chacun a-t-il sa conversation ? | non : une seule est gardée, la dernière enregistrée | oui |
| Chacun a-t-il sa mémoire de travail ? | non : les résultats de l'un arrivent dans les messages de l'autre | oui |
| Chacun a-t-il son terminal ? | non : dossier et variables communs | oui |
| Coût sur le PC | 43 Mo | environ 32 Mo et 0,06 s de démarrage par agent |

Causes dans CSAgent : un seul `ConfirmationBroker` avec une seule demande en attente, un seul `HybridMemoryManager` et un seul
`conversation.json` par processus (`ApiEndpoints.cs`, `SseObserver.cs`), un terminal nommé `default` pour tous (`ShellTools.cs`).

Un processus réutilisé par une autre branche lui transmet aussi l'ancienne conversation : il faut donc un processus **neuf** à chaque
branche.

### Ce qui bloque dans FlowPortal

| Constat | Vérifié par | Étape |
| --- | --- | --- |
| Une instruction de plus de **8 000 caractères environ** est refusée (HTTP 414), car elle part dans l'adresse. Un accent en compte 6. Une synthèse de plusieurs avis dépasse vite cette limite. **Concerne déjà les workflows actuels.** | essai : 7 900 passe, 8 300 échoue ; en POST, 200 000 passent | 01, **corrigé** |
| Après **10 minutes**, le portail affiche une erreur et accepte un nouveau lancement, mais l'ancien **continue en arrière-plan**. **Concerne déjà les workflows actuels.** | essai avec une limite de 1 s : l'étape suivante s'exécute quand même | 01, **corrigé** |
| `AgentWorker` ne gère qu'un processus (un fichier pid, un journal, une adresse globale) | lecture de `csagent_worker.py` | 02 |
| Dans une branche, les réflexions de l'agent partent dans la console, pas dans le portail | prototype | 05 |
| Deux accords demandés en même temps : le premier n'est jamais reçu et finit en refus | essai | 07 |

### Ce qui bloque dans CSAgent

- **Aucun mode lecture seule.** Même sans `--yes`, `sh` et `copy_file` écrivent sans demander d'accord (essai : deux fichiers écrits,
  aucune demande). Refuser toutes les demandes d'accord ne suffit donc pas. Il faut une petite option côté CSAgent (étape 03 : `--read-only`, CSAgent 0.9.24).
- **La consommation n'est pas transmise** par l'API : FlowPortal ne peut pas afficher les jetons de chaque agent (étape 06).

## Choix retenu

**Un processus CSAgent neuf par branche, arrêté dès que la branche est finie.**

| Solution | Pour | Contre |
| --- | --- | --- |
| **A. Un processus par agent** (retenue, A1) | tout est séparé d'office ; aucun changement de CSAgent pour la séparation ; **Arrêter** tue vraiment l'agent | plusieurs processus à surveiller |
| B. Des sessions dans un seul CSAgent | un seul processus | il faut séparer un par un la conversation, la mémoire, les accords, les terminaux et Excel ; un oubli mélange deux agents |
| C. Un seul CSAgent, sans rien changer | rien à faire | mélange des accords et des mémoires : à exclure |

Conséquence à connaître : un agent de branche **ne connaît pas les étapes précédentes**. Tout ce dont il a besoin doit être dans son
`prompt`, avec des `{{variables}}`. Aujourd'hui, les étapes `agent` qui se suivent partagent la même conversation ; elles ne changent pas.

## Étapes

```mermaid
flowchart LR
  A00[00 Essai sur le PC] --> A02[02 Un CSAgent par agent]
  A01[01 Socle] --> A04
  A02 --> A04[04 Agents dans parallel]
  A03[03 Lecture seule] --> A04
  A04 --> A05[05 Portail et exemple]
  A05 --> A06[06 Coût]
  A05 --> A07[07 Accords simultanés]
  A07 --> A08[08 Agents qui écrivent]
```

| # | Étape | Phase | Dépend de | Sous-étapes | Statut |
| --- | --- | --- | --- | --- | --- |
| 00 | [Essai sur le PC et décisions](00-essai-pc/README.md) | 0 · vérifier | — | 2/2 | fait |
| 01 | [Socle : longues instructions, longs lancements](01-socle/README.md) | 1 · préparer | — | 2/2 | fait |
| 02 | [Un CSAgent par agent](02-agent-dedie/README.md) | 1 · préparer | 00 | 5/5 | fait |
| 03 | [Agents en lecture seule](03-lecture-seule/README.md) | 1 · préparer | — | 3/3 | codé et testé, reste l'essai sur le PC et la publication de CSAgent 0.9.24 |
| 04 | [Étape `agent` dans une branche `parallel`](04-branches-agent/README.md) | 2 · agents lecteurs | 01, 02, 03 | 0/6 | à faire |
| 05 | [Suivi dans le portail et exemple complet](05-portail/README.md) | 2 · agents lecteurs | 04 | 0/4 | à faire |
| 06 | [Coût par agent](06-cout/README.md) | 3 · facultatif | 05 | 0/3 | à faire |
| 07 | [Plusieurs accords en même temps](07-accords/README.md) | 3 · facultatif | 05 | 0/4 | à faire |
| 08 | [Agents qui écrivent](08-agents-qui-ecrivent/README.md) | 3 · facultatif | 07 | 0/4 | à faire |

**L'objectif est atteint à la fin de l'étape 05.** La phase 3 se décide après usage. L'étape 01 est utile même si le projet s'arrête là.

## Décisions

Prises par Artydev le 2026-12-23.

| # | Question | Proposition | Étape | Décision |
| --- | --- | --- | --- | --- |
| A1 | Un processus par agent, ou des sessions dans CSAgent ? | un processus par agent | 02 | un processus par agent |
| A2 | Ajouter une option `--read-only` à CSAgent ? | oui : sans elle, la lecture seule n'est qu'une consigne au modèle | 03 | oui, ajouter `--read-only` |
| A3 | Combien d'agents en même temps, au plus ? | 3, à ajuster après l'étape 00 | 04 | 3 agents en même temps, confirmé par l'essai |
| A4 | Si un agent échoue ? | comme pour `parallel` aujourd'hui : les autres finissent, l'étape est en erreur ; `continue_on_error` laisse la synthèse se faire | 04 | l'étape est en erreur, les autres agents continuent |
| A5 | Autoriser aussi `route` et les sous-workflows avec agent dans une branche ? | pas dans la première version | 04 | pas de routage dans cette version ; les sous-workflows avec agent restent exclus aussi, selon la proposition |

## Hors périmètre

- Agents qui se parlent ou qui en lancent d'autres : le graphe reste écrit dans le YAML.
- Plusieurs workflows lancés en même temps dans le portail.
- Reprise d'une seule branche : **Reprendre** refait toute l'étape `parallel`, comme aujourd'hui.

## Méthode

Le projet a sa propre branche longue, `evolution-agents`, créée depuis `main`. Chaque étape y arrive par une pull request ; la branche
rejoint `main` à la fin d'une phase.

La même que pour `evolution-graphe/` : une sous-étape à la fois, ses tests écrits d'abord, puis la suite complète et
`engine.py --check` ; un commit par sous-étape ; un `RAPPORT.md` en français à la fin de chaque étape. Les tests prévus sont décrits
dans chaque README et seront écrits au début de l'étape. Ils utilisent un faux CSAgent, sauf mention contraire.
