# 07.06 · Étapes non rejouables

Étape : [07 · Sauvegarde et reprise d'un lancement](../README.md) · statut : fait

## Objectif

Si le lancement s'est arrêté **pendant** une étape à effet de bord (`shell`, `http_post`, `file_write`…), la reprise refuse de la rejouer sans `resume_force=True`.

## Travail

1. Liste des types non rejouables dans `sauvegarde.py` (décision d'équipe : shell, python, http_post, file_write, mcp_call, agent ?).
2. Si `en_cours` désigne une telle étape : `workflow_error` « l'étape X était en cours : vérifiez son effet puis reprenez avec forçage ».
3. Portail : le bouton **Reprendre** propose alors « Reprendre quand même » après confirmation.

## Tests intermédiaires

Fichier : [`test_07_06_non_rejouables.py`](test_07_06_non_rejouables.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `NonRejouables.test_refus_sans_forcage` | une étape shell interrompue n'est pas rejouée |
| `NonRejouables.test_forcage` | avec resume_force, l'étape est rejouée |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 07-reprise/06-non-rejouables
```

## Fini quand

- [x] tests verts
- [ ] liste des types validée en équipe

## Réalisation (2026-12-23)

- Liste `sauvegarde.NON_REJOUABLES` : `shell`, `python`, `http_post`, `file_write`, `mcp_call`, `agent`. Un
  sous-workflow est non rejouable s'il contient l'une de ces étapes, à n'importe quel niveau.
- La règle vaut aussi pour une étape terminée **en erreur** : une commande qui échoue a pu agir en partie.
- `RepriseRefusee.forcable` distingue ce refus, que l'utilisateur peut lever, des autres (YAML modifié…), qu'il ne
  peut pas lever.
- Un test vérifie que chaque type d'étape est classé : un nouveau type oublié le fait échouer.
- 5 tests ajoutés (`tests/test_reprise.py`, classe `NonRejouablesTests`).
- **Reste à faire par l'équipe** : valider la liste (D7).
