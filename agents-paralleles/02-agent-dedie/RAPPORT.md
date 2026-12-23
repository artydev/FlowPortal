# Rapport · Étape 02 · Un CSAgent par agent

Date : 2026-12-23 · Statut : **fait**, essayé sur le PC · Branche : `claude/project-thread-nmkssp` (vers `evolution-agents`)

## En bref

FlowPortal sait maintenant lancer un CSAgent neuf pour une seule tâche, puis l'arrêter, sans en laisser traîner. **Rien ne change
encore à l'écran ni dans le YAML** : les agents d'une étape `parallel` s'en serviront à l'étape 04.

## Ce qui a été fait

| Sous-étape | Résultat |
| --- | --- |
| 02.01 Démarrer et arrêter | port libre, clé neuve, arrêt à la fin du bloc même en cas d'erreur |
| 02.02 Mémoire et journal | une mémoire par agent, effacée à la fin ; journal gardé après un échec (les 10 derniers) |
| 02.03 Aucun oubli | arrêt avec le portail ; après un plantage, arrêt au démarrage suivant |
| 02.04 Échec de démarrage | message qui dit quoi faire, avec la fin du journal et son emplacement |
| 02.05 Arrêt pendant le démarrage | immédiat (0,1 s avec le vrai CSAgent sous Linux) |

Le code est dans `agents_dedies.py`. Le lancement et l'arrêt d'un processus, communs avec le CSAgent principal, sont extraits de
`csagent_worker.py` ; le comportement du principal ne change pas.

## Comment un reste est reconnu

Chaque agent a une fiche dans `tmp/agents/` : son numéro de processus, celui de son FlowPortal et leurs **instants de création**.
Windows réutilise les numéros ; l'instant de création évite d'arrêter un autre programme. Un agent n'est arrêté que si son FlowPortal
a disparu. Dans le doute, FlowPortal ne touche à rien.

## Vérifications

| Contrôle | Résultat |
| --- | --- |
| Suite du dépôt | **705** tests, 1 ignoré (682 avant, 23 ajoutés) |
| `engine.py --check` sur les workflows et modèles | aucune erreur |
| Vrai CSAgent (`44e7a2a`, Linux) et faux modèle : 3 agents ensemble | chacun ne voit que sa question ; démarrage 0,6 s, arrêt 0,03 s ; aucun fichier restant |
| Vrai portail : fermeture | l'agent et le CSAgent principal s'arrêtent |
| Vrai portail tué de force, puis relancé | les deux restes sont arrêtés, le nouveau CSAgent démarre |
| Python pour Windows, sous Wine | 22 des 23 nouveaux tests passent ; le dernier (`CSAGENT_URL`) n'a pas pu être conclu, Wine lui-même s'arrêtant |

### Sur le PC (Windows, vrai CSAgent, vrai modèle), le 2026-12-23

| Essai | Résultat |
| --- | --- |
| Usage normal | OK : démarré en 0,58 s, arrêté en 0,51 s |
| Arrêt au démarrage | OK : tout est fini en 0,72 s |
| Plantage | OK : l'agent laissé est arrêté |

La suite complète des tests sur le PC n'a pas encore été rapportée.

## À savoir

1. **Clé du modèle absente** : CSAgent démarre quand même. L'erreur « API Key not set. » arrive à la première question.
2. **Plantage** : les agents restent actifs jusqu'au prochain démarrage du portail.
3. **Arrêt de force** : un agent dédié n'a rien à enregistrer. Le CSAgent principal garde son arrêt en deux temps.
4. **Non essayé** : FlowPortal en exécutable compilé.

## Essai sur le PC

```
cd c:\temp\FlowPortal
git fetch
git switch claude/project-thread-nmkssp
py agents-paralleles/02-agent-dedie/essai_agent_dedie.py
py -m unittest discover -s tests -p "test_*.py"
```

Le premier script dure quelques secondes et pose une seule question au modèle. Il doit afficher trois lignes `OK` (usage normal,
arrêt au démarrage, plantage), puis « Tout est bon. ».

## Suite

Étape 03 : l'option `--read-only` de CSAgent, pour garantir qu'un agent de branche ne modifie rien.
