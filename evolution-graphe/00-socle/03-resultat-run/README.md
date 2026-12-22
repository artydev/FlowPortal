# 00.03 · run() renvoie un résultat

Étape : [00 · Socle commun](../README.md) · statut : à faire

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

- [ ] tests verts
- [ ] les appelants actuels de `run()` fonctionnent sans changement
