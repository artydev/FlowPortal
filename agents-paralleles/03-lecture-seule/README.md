# 03 · Agents en lecture seule

Phase 1 · statut : codé et testé, reste l'essai sur le PC · dépend de : rien · **touche aussi le dépôt CSAgent**

## Objectif

Garantir qu'un agent de branche ne modifie rien, même si le modèle essaie. Deux agents qui modifient le même fichier en même temps
perdraient le travail de l'un, et un agent qui n'écrit pas n'a aucun accord à demander.

## Pourquoi changer CSAgent

L'outil `sh` peut tout faire et ne demande jamais d'accord. FlowPortal ne peut pas le bloquer de l'extérieur. Écrire « ne modifie rien »
dans l'instruction n'est pas une garantie.

## Sous-étapes

### 03.01 · Option `--read-only` dans CSAgent

Une **liste d'outils permis** : un outil ajouté plus tard est refusé par défaut.

| Permis | Refusés |
| --- | --- |
| `read_file`, `read_json`, `list_dir`, `tree`, `search_files`, `parse_output`, `read_msg`, `git_status`, `git_diff`, `git_log`, `git_branch`, `web_search`, `fetch_url` | tout le reste, dont `sh`, `run_terminal`, `excel_command`, `http_request`, `copy_file`, `zip`, `git_add` et les outils MCP |

Les outils refusés ne sont pas proposés au modèle, et sont bloqués s'il les appelle quand même.

| Test prévu (dépôt CSAgent) | Vérifie |
| --- | --- |
| liste envoyée au modèle | seulement les outils permis |
| appel forcé de `sh`, `write_file`, d'un outil MCP | refusé, rien n'est écrit |

### 03.02 · FlowPortal l'active et le vérifie

CSAgent **ignore sans rien dire** une option qu'il ne connaît pas. FlowPortal doit donc s'assurer, avant de lancer un agent, que la
version installée connaît `--read-only` (présent dans `csagent --help`), et refuser sinon.

| Test prévu | Vérifie |
| --- | --- |
| CSAgent trop ancien | refus avec un message qui demande la mise à jour |

### 03.03 · Contrôle du sens des outils

Relire un par un les outils permis avec Artydev : `web_search` et `fetch_url` ne modifient rien sur le PC, mais envoient une adresse à
l'extérieur.

## Réalisation

- CSAgent 0.9.24 : `Core/Agent/ReadOnlyMode.cs`, tests dans `Tests/ReadOnlyModeTests.cs` (9).
- `agents_dedies.py` : `agent_dedie(…, lecture_seule=True)` ; l'étape 04 l'utilisera pour chaque branche. Tests dans
  `tests/test_agents_dedies.py` (5).
- Ajouté au plan : en lecture seule, `fetch_url` refuse les adresses de ce PC. Une simple lecture suffit à faire agir certains
  programmes : `csagent --ui` lance un agent avec tous ses outils sur `GET /api/chat?prompt=…`.
- 03.03 : la relecture est dans le [rapport](RAPPORT.md#les-13-outils-relus-un-par-un).

## Fini quand

- [ ] une nouvelle version de CSAgent est publiée avec l'option
- [ ] un vrai agent à qui l'on demande d'écrire un fichier n'y arrive pas : `essai_lecture_seule.py`
