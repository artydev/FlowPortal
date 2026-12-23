# 07 · Sauvegarde et reprise d'un lancement

Référence : **P4** du document « FlowPortal : évolutions vers un moteur de graphe d'orchestration LLM » · Phase 3 · robustesse · statut : fait

## Objectif

Ne plus tout relancer après un plantage, une fermeture du portail ou une validation humaine qui attend
jusqu'au lendemain. Après chaque étape, le moteur écrit l'état du lancement (`state.json`) ; un lancement
« Arrêté » ou en erreur peut repartir de l'étape suivante, à condition que le YAML n'ait pas changé.

## Dépend de

00 · socle, 01 · max_visits (compteurs à sauvegarder), 05 · variables d'état (état à sauvegarder)

## Fichiers touchés

- `sauvegarde.py` (nouveau : écriture atomique, lecture, verrou, règles de reprise, purge)
- `masquage.py` (nouveau : valeurs secrètes, repris de `portal.py`)
- `engine.py` (`checkpoint_dir`, `resume_from`, `resume_force`)
- `portal.py`, `app.py` (dossier des sauvegardes à côté de l'exécutable, bouton Reprendre)
- `ui/portal.html`, `ui/workflow-panel.js`, `ui/run-result.js`, `ui/engine-events.js`, `ui/core.js`

## Sous-étapes

| # | Sous-étape | Tests | Statut |
| --- | --- | --- | --- |
| 01 | [Écriture de state.json](01-ecriture/README.md) | 3 | fait |
| 02 | [Mise à jour après chaque étape](02-apres-chaque-etape/README.md) | 1 | fait |
| 03 | [Reprise depuis l'étape suivante](03-reprise/README.md) | 1 | fait |
| 04 | [Refus si le YAML a changé](04-yaml-modifie/README.md) | 1 | fait |
| 05 | [Masquage des secrets](05-secrets/README.md) | 1 | fait |
| 06 | [Étapes non rejouables](06-non-rejouables/README.md) | 2 | fait |
| 07 | [Bouton Reprendre dans le portail](07-portail/README.md) | manuel | fait |
| 08 | [Purge des anciennes sauvegardes](08-purge/README.md) | 1 | fait |

Lancer tous les tests de l'étape :

```
python evolution-graphe/lancer_tests.py 07-reprise
```

Bilan : [RAPPORT.md](RAPPORT.md).

## Points d'attention

- `run_id` est aujourd'hui à la seconde (`nom_AAAA-MM-JJ_HH-MM-SS`) : deux lancements dans la même seconde
  partageraient leur dossier de sauvegarde. Ajouter un suffixe unique (sous-étape 01).
- Le `ctx` sauvegardé peut contenir des données sensibles (sorties de commandes, réponses HTTP) :
  même masquage que `runs.jsonl`, et purge automatique.

## Définition de « fini »

- [x] les 8 sous-étapes sont terminées
- [x] la suite existante passe toujours (`py -m unittest discover -s tests -p "test_*.py"`)
- [x] types d'étapes non rejouables notés dans AVANCEMENT.md (D7, valeur par défaut à confirmer par l'équipe)
- [x] le dossier des sauvegardes est ajouté au `.gitignore`
