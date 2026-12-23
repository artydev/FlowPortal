# Rapport · Étape 05 · Suivi des agents dans le portail, exemple complet

Date : 2026-12-23 · Statut : **codé et testé**, à essayer sur le PC · Branche : `claude/project-thread-uxnn14`, vers `evolution-agents`

## En bref

Pendant une étape `parallel`, on voit maintenant ce que fait chaque agent : sa dernière réflexion et l'outil qu'il utilise. Un workflow prêt
à l'emploi, `revue_parallele.yaml`, fait relire un fichier par trois agents, puis réunit leurs avis dans un rapport.

## Ce qui a été fait

| Sous-étape | Résultat |
| --- | --- |
| 05.01 Événements | chaque réflexion porte le nom de sa branche (`revue/securite`) et passe par le fil du moteur |
| 05.02 Affichage | deux lignes sous chaque agent au travail : réflexion, puis outil ; elles disparaissent quand il a fini |
| 05.03 Mode MCP | `csflow_status` donne `last_thought` pour chaque étape où un agent travaille |
| 05.04 Exemple et guide | `workflows/revue_parallele.yaml` et `docs/agents-paralleles.md` |

## Écarts avec le plan

1. **Deux lignes au lieu d'une.** CSAgent envoie une réflexion et l'outil qui la suit au même instant : sur une seule ligne, l'outil
   cachait toujours la réflexion.
2. **Aussi dans le chat et l'interface classique**, qui suivent les mêmes lancements. Dans l'interface classique, chaque ligne du journal
   commence par le nom de l'agent, sinon les trois se mélangent.
3. **Aussi pour une étape `agent` ordinaire**, comme la synthèse.

## Vérifications

| Contrôle | Résultat |
| --- | --- |
| Suite Python | **738** tests, 1 ignoré (732 avant, 6 ajoutés) |
| Tests JavaScript | **43** (41 avant, 2 ajoutés) |
| `engine.py --check` sur les workflows et modèles | aucune erreur |
| Chromium, CSAgent 0.9.24 compilé (Linux) et **faux modèle** | `revue_parallele.yaml` va au bout dans le portail, le chat et l'interface classique, sans erreur JavaScript ; aucun processus restant |

## À savoir

1. **Non essayé** : Windows, le vrai modèle, l'exécutable compilé. La qualité de la synthèse n'est donc pas encore connue : le faux modèle
   récite des réponses écrites d'avance.
2. Si le modèle appelle un outil sans rien dire, seule la ligne de l'outil change.
3. Dans le panneau du portail, trois branches s'affichent sur deux colonnes, la troisième en dessous : il est trop étroit pour trois.
4. Les réflexions ne sont pas gardées dans l'historique, seulement la réponse de chaque agent.
5. Si un relecteur échoue, `revue_parallele.yaml` s'arrête, et **Reprendre** refait les trois relectures. Le guide dit comment faire la
   synthèse malgré un avis manquant.

## Essai sur le PC

```
cd c:\temp\FlowPortal
git fetch
git switch claude/project-thread-uxnn14
py app.py
```

Ouvrir **revue parallele**, garder `nodes/http_node.py` ou indiquer un autre fichier du dossier, puis **Lancer**. Quatre questions sont
posées au modèle. À vérifier : chaque agent montre ses propres lignes, et `tmp/revue_parallele.md` contient une synthèse utile.

## Suite

L'objectif de la feuille de route est atteint dès que cet essai est bon. Les étapes 06 (coût par agent), 07 (accords simultanés) et 08
(agents qui écrivent) sont facultatives : à décider après usage.
