# Rapport · Étape 03 · Agents en lecture seule

Date : 2026-12-23 · Statut : **terminée**, essayée sur le PC, CSAgent 0.9.24 publié · Branches : `claude/project-thread-7iwdel` dans les deux
dépôts, vers `main` pour CSAgent et vers `evolution-agents` pour FlowPortal

## En bref

CSAgent a une option `--read-only` : l'agent peut lire, mais tout outil qui modifie quelque chose est bloqué par CSAgent lui-même,
quoi que décide le modèle. FlowPortal sait la demander, et refuse de lancer l'agent si le CSAgent installé est trop ancien. **Rien ne
change encore à l'écran ni dans le YAML** : l'étape 04 s'en servira.

## Ce qui a été fait

| Sous-étape | Résultat |
| --- | --- |
| 03.01 Option `--read-only` (CSAgent 0.9.24) | 13 outils permis ; les autres sont cachés au modèle et refusés s'il les appelle, même avec `--yes`, sans demande d'accord ; aucun serveur MCP contacté |
| 03.02 FlowPortal l'active et le vérifie | `agent_dedie(…, lecture_seule=True)` cherche `--read-only` dans `csagent --help`, une seule fois par version installée, et refuse sinon |
| 03.03 Relecture des outils | ci-dessous |

## Les 13 outils, relus un par un

| Outils | Modifient quelque chose ? |
| --- | --- |
| `read_file`, `read_json`, `list_dir`, `tree`, `search_files`, `read_msg` | non |
| `parse_output` | non, il ne touche à aucun fichier |
| `git_log`, `git_branch` | non |
| `git_status`, `git_diff` | git mettait à jour son index au passage : **c'est maintenant désactivé** dans ce mode |
| `web_search` | rien sur le PC ; le texte cherché part chez DuckDuckGo |
| `fetch_url` | rien sur le PC, mais l'adresse part à l'extérieur, et **un programme local pouvait agir** : les adresses de ce PC sont maintenant refusées, même après une redirection |

**À confirmer par Artydev** : garder `web_search` et `fetch_url`. Un agent qui a lu un fichier peut en mettre un extrait dans une
adresse. Proposition : les garder, car une recherche ou une relecture en a souvent besoin.

## Vérifications

| Contrôle | Résultat |
| --- | --- |
| Tests de CSAgent | **375** réussis (366 avant, 9 ajoutés) |
| Tests de FlowPortal | **710**, 1 ignoré (705 avant, 5 ajoutés) |
| `engine.py --check` sur les workflows et modèles | aucune erreur |
| CSAgent compilé (Linux) et faux modèle qui force `sh`, `write_file`, `copy_file`, `delete_file` | tout est refusé, fichiers intacts |
| Le même essai sans lecture seule | les fichiers sont modifiés : l'essai détecte bien un échec |
| Page web qui redirige vers un programme du PC | refusé ; sans l'option, le programme est atteint |
| CSAgent sans l'option (`44e7a2a`) | FlowPortal refuse et demande la version 0.9.24 |

## À savoir

1. **CSAgent écrit toujours sa mémoire** ; pour un agent dédié, elle est dans `tmp/agents/` et effacée à la fin.
2. **Un défaut plus ancien de CSAgent, non corrigé ici** : la limite au dossier de travail compare le début du chemin. Depuis
   `c:\temp\projet`, un agent peut donc aussi lire `c:\temp\projet-2`. À corriger à part.
3. Pendant l'essai sur le PC, le vrai modèle a vu qu'il était en lecture seule et n'a pas tenté d'écrire. Le blocage d'un appel
   forcé est donc prouvé par les tests et le faux modèle, pas par cet essai.

## Essai sur le PC

**Résultat, 2026-12-23** (Windows, vrai modèle, CSAgent 0.9.24) : 2/2 `OK`, « Tout est bon. ». L'agent a lu le fichier, et les
fichiers sont restés intacts. Outils appelés : `list_dir` et `read_file`.

Compiler la nouvelle version de CSAgent, dans son dossier :

```
git fetch
git switch claude/project-thread-7iwdel
dotnet publish CsAgent.csproj -c Release -r win-x64 -o c:\temp\csagent-0.9.24
```

Puis l'essayer depuis FlowPortal, sans remplacer le CSAgent actuel :

```
cd c:\temp\FlowPortal
git fetch
git switch claude/project-thread-7iwdel
set CSAGENT_BIN=c:\temp\csagent-0.9.24\CsAgent.exe
py agents-paralleles/03-lecture-seule/essai_lecture_seule.py
```

`set` vaut pour l'invite de commandes ; dans PowerShell, écrire `$env:CSAGENT_BIN="c:\temp\csagent-0.9.24\CsAgent.exe"`. L'essai
pose deux questions au modèle. Il doit afficher deux lignes `OK`, puis « Tout est bon. ».

## Suite

Étape 04 : `type: agent` dans une branche `parallel`.
