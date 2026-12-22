# 00.03 · run() renvoie un résultat

Étape : [00 · Socle commun](../README.md) · statut : fait

## Objectif

`WorkflowEngine.run()` renvoie `{status, message, ctx}` au lieu de `None`. Nécessaire pour l'étape `workflow` (sous-graphe, P3), la reprise (P4) et les tests.

## Travail

1. Faire renvoyer à `_run()` un dictionnaire à chaque sortie : `done`, `error`, `cancelled`.
2. `message` = message de l'étape `end` (ou de l'erreur) ; `ctx` = `self.ctx`.
3. `run()` renvoie ce dictionnaire (le `finally` qui ferme les serveurs MCP reste).
4. Vérifier que `app.py`, `portal.py` et `mcp_server.py` ignorent la valeur ou s'en servent sans casser.

## Tests intermédiaires

Fichier : [`test_00_03_resultat_run.py`](test_00_03_resultat_run.py) (3 tests).

| Test | Vérifie |
| --- | --- |
| `ResultatRun.test_succes` | un workflow terminé renvoie status done et le message de end |
| `ResultatRun.test_erreur` | une étape en échec renvoie status error |
| `ResultatRun.test_annulation` | un arrêt demandé renvoie status cancelled |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 00-socle/03-resultat-run
```

## Fini quand

- [x] tests verts
- [x] les appelants actuels de `run()` fonctionnent sans changement

## Réalisation (2026-12-21)

`run()` renvoie maintenant :

```python
{"status": "done" | "error" | "cancelled",
 "message": "...",      # message de l'étape end, de l'erreur ou de l'arrêt
 "step_id": "...",      # étape où le lancement s'est terminé (None si aucune n'a démarré)
 "ctx": moteur.ctx}     # le même objet que moteur.ctx
```

| Sortie de `_run()` | `status` | `message` | `step_id` |
| --- | --- | --- | --- |
| étape `end` | `done` | message de `end` (résolu) | id de `end` |
| plus d'étape suivante, sans `end` | `done` | `""` | dernière étape exécutée ou sautée |
| étape en erreur sans `continue_on_error` | `error` | sortie de l'étape (message d'erreur) | étape en erreur |
| type d'étape inconnu | `error` | `Unknown node type: '…'` | l'étape |
| erreur du contrôle du fichier (`schema.check`) | `error` | `Workflow non exécuté : ligne N : …` (première erreur) | `None` |
| id d'étape inconnu (`next`, `goto`…) | `error` | `Unknown step id: '…'` | l'id demandé |
| plus de `MAX_STEP_RUNS` étapes | `error` | `Plus de 500 étapes exécutées : boucle probable…` | l'étape suivante |
| arrêt demandé (`cancel`) | `cancelled` | `Arrêté par l'utilisateur` | étape où l'arrêt est constaté |

Choix :

- La clé `step_id` s'ajoute aux trois clés demandées : la reprise (P4) et l'étape `workflow` (P3)
  en auront besoin pour dire où un lancement s'est arrêté.
- Les événements émis (`workflow_done`, `workflow_error`, `workflow_cancelled`…) sont strictement
  les mêmes qu'avant ; le résultat ne fait que les doubler.
- Le `finally` qui ferme les serveurs MCP reste dans `run()`. Une exception inattendue n'est pas
  transformée en résultat : elle remonte comme avant, et les appelants l'attrapent déjà.
- Appelants vérifiés : `app.py` (`engine.run()` dans un fil), `mcp_server.py` (`_worker`) et la
  ligne de commande (`python engine.py wf.yaml`) ignorent la valeur ; `portal.py` n'appelle pas
  `run()`. Le code de sortie de la ligne de commande reste 0, comme avant.

Tests ajoutés à `tests/test_engine.py`, classe `ResultatRunTests` (7 tests) : `done` avec et sans
`end`, erreur d'étape (événements inchangés), `continue_on_error`, erreur de contrôle du fichier,
`MAX_STEP_RUNS`, arrêt avant la première étape.
