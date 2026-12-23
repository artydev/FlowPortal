# FlowPortal — portail de workflows pour CSFlow  

> Un portail local où chaque workflow est une carte : on le lance en un clic, on lit et on modifie son YAML,
> on retrouve le résultat de chaque lancement. FlowPortal repose sur le moteur de **CSFlow** (Python × CSAgent),
> dont toute la documentation ci-dessous reste valable.

## État du projet

| Élément | État |
|---|---|
| Moteur, nœuds, client et serveur MCP, interface CSFlow | repris de CSFlow (commit `625a317` et PR #9) |
| `portal.py` : cartes, prérequis, lecture et écriture validée du YAML, historique des lancements | **fait**, testé (`tests/test_portal.py`) |
| Exécutable compilé : `FlowPortal.exe` (Windows) / `FlowPortal` (Linux), à la place de `CSFlow.exe` | **fait** (scripts de build et de démarrage, exemples `mcp.*.example`) |
| Page du portail (`ui/portal.html`), ouverte par défaut (`--classic` pour l'ancienne interface) : cartes, lancement avec paramètres, validations et saisies, YAML (lecture, édition, plein écran), résultat de chaque lancement | **fait** |
| Onglet **Graphe** du portail : étapes, branches et boucles d'un workflow, suivi en direct, chemin d'un lancement passé (`Portal.graph`, `ui/graph-layout.js`, `ui/graph-view.js`) | **fait**, testé (`tests/test_portal.py`, `node --test tests/js/*.test.js`, étape 03 de `evolution-graphe/`) |
| `engine.py` : `WorkflowEngine(..., inputs={...})` remplace les valeurs du bloc `inputs:` | **fait**, testé |
| `engine.py` : `WorkflowEngine.run()` renvoie `{status, message, step_id, ctx}` (`status` : `done`, `error` ou `cancelled`) ; gabarits `{{…}}` sur des chemins imbriqués | **fait**, testé (`tests/test_engine.py`, étape 00 de `evolution-graphe/`) |
| Création d'un workflow depuis le portail (à la main, ou décrite à CSAgent par la voix ou au clavier) et modification assistée d'un workflow existant (`assist.py`) | **fait**, testé (`tests/test_assist.py`) |

### Lancer le portail

| Windows (exe compilé) | Linux (exe compilé) | Depuis les sources |
|---|---|---|
| `FlowPortal.exe` | `./FlowPortal` | `python app.py` |

Le portail s'ouvre par défaut. Pour l'interface classique de CSFlow, ajoutez `--classic` (`FlowPortal.exe --classic`,
`python app.py --classic`) ; elle reste aussi accessible depuis le portail (« Interface classique »).
Un seul workflow s'exécute à la fois. Le bouton **Arrêter** interrompt tout de suite un script `python`, une commande `shell`
(avec leurs processus fils) ou une étape CSAgent, et libère une validation ou une saisie en attente ; les autres étapes
(HTTP, MCP…) se terminent d'abord, puis le workflow s'arrête. Le lancement est enregistré avec le statut « Arrêté ».
Une étape CSAgent arrêtée coupe seulement la connexion du portail : le worker CSAgent peut poursuivre son travail de son côté. L'historique est écrit dans `runs.jsonl`, à côté de l'exécutable (200 lancements au plus ;
les valeurs des variables d'environnement qui ressemblent à des secrets, comme `GOAL_API_KEY`, y sont masquées).

**Reprendre** un lancement arrêté, en erreur ou interrompu (portail fermé, plantage) : ouvrez-le dans l'historique, où il
porte la mention « à reprendre ». Il repart de l'étape où il s'est arrêté, sans refaire les précédentes. Le portail tient
pour cela un état à jour dans `sauvegardes/<run_id>/state.json`, effacé quand le lancement se termine
(les 50 plus récents sont gardés).

- Le workflow ne doit pas avoir changé depuis ; sinon, relancez-le. Les sous-workflows ne sont pas vérifiés.
- Une étape à effet de bord (`shell`, `python`, `http_post`, `file_write`, `mcp_call`, `agent`) interrompue ou en échec
  n'est rejouée qu'après confirmation (**Reprendre quand même**) : elle a pu agir en partie.
- Un sous-workflow interrompu est rejoué depuis son début.
- Un lancement n'a pas de durée limite : **Arrêter** l'interrompt, et chaque étape a son propre `timeout`.
- Une validation ou une saisie restée sans réponse (10 minutes) n'est pas un refus : le lancement s'arrête sur cette étape
  et peut être repris plus tard, même le lendemain.
- Les valeurs secrètes (variables d'environnement, entrées comme `api_key`) sont masquées dans la sauvegarde.
  `{{env.NOM}}` est relu à la reprise, mais le résultat d'une étape déjà faite qui contenait la clé vaut `***`. Une entrée
  secrète saisie au lancement empêche la reprise.

Depuis le portail, l'édition d'un workflow est validée par le moteur avant l'écriture, et l'ancienne version est gardée en `.bak`.
Une étape `user_input` avec `voice: true` propose le bouton **Dicter** (prise de note vocale) : le navigateur enregistre,
CSAgent transcrit (worker `--api` démarré, comme dans l'interface classique), et le texte s'ajoute à la zone de saisie pour être relu et corrigé avant validation.
Le micro n'est accessible que si la page est ouverte en `localhost`, ce qui est le cas du portail.

### Liste, modification, copie, renommage et suppression

Le bouton **Vue liste** remplace les cartes par un tableau (workflow, nombre d'étapes, dernier lancement, prérequis manquants) avec, pour chaque ligne, **Lancer**, **Modifier** (ouvre directement l'éditeur plein écran), **Dupliquer**, **Renommer** et **Supprimer**. La recherche et les filtres s'appliquent aux deux vues, et le choix de la vue est retenu par le navigateur.
**Dupliquer** copie le workflow sous un nouveau nom (proposé : `<nom>-copie`) et met à jour son `name:` pour que les deux cartes se distinguent ; **Renommer** change le nom du fichier (sa copie `.bak` et l'historique des lancements suivent ; le `name:` est mis à jour seulement s'il était identique à l'ancien nom). Ces deux actions existent aussi dans le panneau d'un workflow ; renommer est refusé pendant un lancement.
**Supprimer** (également dans le panneau d'un workflow) demande une confirmation puis **déplace** le fichier dans `workflows/.corbeille/` (avec la date dans le nom, et sa copie `.bak`) : rien n'est effacé définitivement, on le récupère en le recopiant à la main dans `workflows/`. L'historique des lancements est conservé. La suppression est refusée pendant un lancement ou une demande à l'assistant. Ajoutez `workflows/.corbeille/` à votre `.gitignore`.

### Créer et modifier un workflow depuis le portail

Le bouton **+ Nouveau workflow** demande un nom de fichier (`.yaml` ajouté si besoin, refus si le nom existe déjà) puis un point de départ :
un squelette vide, un workflow à une étape, un workflow avec validation humaine, ou **Décrire à CSAgent**. Le workflow s'ouvre dans l'éditeur plein écran,
**sans être enregistré** : le fichier n'est créé que par **Enregistrer**, après la validation habituelle du moteur. Fermer l'éditeur abandonne le brouillon.

L'onglet **Assistant** de l'éditeur (également accessible par le bouton « Assistant » de l'éditeur du panneau) sert aussi bien à créer qu'à modifier un workflow existant :

1. Écrivez la demande (« ajoute une étape qui écrit le résultat dans un fichier ») ou cliquez sur **Dicter** (micro, transcription par CSAgent) ; relisez, puis **Envoyer à CSAgent** (Ctrl + Entrée).
2. CSAgent travaille sur une **copie** du YAML (`tmp/assist/<id>/draft.yaml`), jamais sur le fichier du workflow. Si le résultat ne passe pas la validation, le portail lui renvoie les erreurs (deux corrections au plus).
3. Vous recevez une **proposition** avec les lignes ajoutées et supprimées. **Appliquer dans l'éditeur** remplace le texte de l'éditeur (toujours non enregistré) ; **Rejeter** l'abandonne. Si vous avez modifié le texte entre-temps, un second clic confirme l'écrasement.
4. Les échanges restent visibles tant que l'éditeur est ouvert ; la fermeture efface l'historique de la conversation et les brouillons de `tmp/assist`.

Conditions : un worker CSAgent joignable (`--api`, comme pour une étape `agent`) ; la dictée demande en plus le micro (page ouverte en `localhost`). Le résultat d'un LLM varie : relisez toujours le diff.
Si CSAgent demande une confirmation (`Auto-approve: OFF`), elle s'affiche dans le panneau de l'assistant. **Arrêter** coupe la connexion avec CSAgent (le worker peut poursuivre de son côté).
L'assistant et les lancements de workflows ne s'exécutent pas en même temps.

`portal.py` n'a aucune dépendance au navigateur : il peut être testé et utilisé sans interface.

| Fonction | Rôle |
|---|---|
| `Portal.list_cards()` | un dictionnaire par workflow : titre, résumé, entrées, étapes, étiquettes (CSAgent, validation humaine, MCP), prérequis manquants, dernier lancement |
| `Portal.check_yaml(texte)` / `save_yaml(nom, texte)` | validation par `schema.check`, refus s'il y a des erreurs, copie `.bak`, écriture atomique, nom de fichier contrôlé |
| `Portal.recorder(nom, inputs)` | transforme les événements du moteur en un enregistrement (`runs.jsonl`, 200 lancements au plus, secrets masqués) |
| `Portal.runs()` / `get_run(id)` | historique, du plus récent au plus ancien |

Les prérequis d'une carte sont déduits des étapes `mcp_tools` / `mcp_call` : serveur absent de `mcp.json`, ou variable
`${VAR}` de ce serveur non définie dans l'environnement. Les clés ne sont jamais lues ni affichées, seulement leur présence.

---

# CSFlow — Python × CSAgent

> Automatisation de workflows : Python enchaîne les étapes, CSAgent s'occupe du raisonnement. 

---

## Démarrage rapide 

CSFlow tourne sous **Windows** et sous **Linux / WSL**. Les commandes sont données pour les deux ;
sauf mention contraire, le reste de ce document vaut pour les deux systèmes.

**1. Installer les dépendances** (Python 3.10 ou plus récent ; inutile avec l'exe compilé)

| Windows | Linux / WSL |
|---|---|
| `pip install -r requirements.txt` | `pip install -r requirements.txt` (ou `sudo apt install python3-yaml` pour le seul mode MCP) |

Sur les distributions Linux récentes, `pip` refuse d'installer hors d'un environnement virtuel :
`python3 -m venv .venv && . .venv/bin/activate`, puis la commande ci-dessus.

**2. Lancer CSAgent** *depuis le dossier de CSFlow* (CSAgent n'écrit que dans son dossier courant ;
`start_agent` doit être placé à côté de l'exécutable — la compilation l'y copie dans `build/`)

| Windows | Linux / WSL |
|---|---|
| `set ALBERT_API_KEY=ta-cle` | `export ALBERT_API_KEY=ta-cle` |
| `start_agent.bat` | `./start_agent.sh` |

Les deux scripts démarrent CSAgent en mode API (port 8080) **puis** CSFlow, et arrêtent CSAgent à la
fermeture de CSFlow. Variables facultatives : `MODEL` (nom du modèle ; sinon routage automatique),
`PORT`, `API_KEY`, `CSAGENT_BIN`.

**Lancement unique (recommandé).** Avec `python app.py --chat` (ou l'exécutable), FlowPortal démarre lui-même CSAgent : il le cherche (variable `CSAGENT_BIN`, sinon à côté de FlowPortal, sinon dans le `PATH`), choisit un port libre, génère une clé aléatoire, le lance dans son dossier, attend qu'il réponde puis l'arrête à la fermeture. Le voyant de CSAgent, dans l'en-tête du chat et du portail, indique « CSAgent : démarrage… » puis « CSAgent actif » ; s'il s'arrête ou ne démarre pas, un clic sur le voyant le relance et l'infobulle donne la raison (dernières lignes de `csagent.log`). Seule la clé du modèle (`ALBERT_API_KEY`) doit être dans l'environnement. Variables facultatives : `CSAGENT_BIN` (chemin de CSAgent), `CSAGENT_MODEL` (nom du modèle), `CSFLOW_AGENT_START_TIMEOUT` (secondes d'attente au démarrage, 45 par défaut). Un workflow lancé pendant le démarrage attend que CSAgent soit prêt.

FlowPortal ne démarre **pas** CSAgent quand `CSAGENT_URL` est défini (mode ci-dessous, utilisé par `start_agent` / `start_csagent`) ni quand `CSFLOW_NO_AGENT=1`.

**Adresse de CSAgent (mode externe).** FlowPortal appelle CSAgent à l'adresse de la variable d'environnement `CSAGENT_URL` (défaut `http://localhost:8080`) avec la clé `CSAGENT_KEY` (défaut `demo-secret`). Les scripts `start_agent` / `start_csagent` les renseignent d'après leurs réglages `PORT` et `API_KEY` : pour changer de port, modifiez ces deux lignes en haut du script. Si vous lancez CSAgent vous-même sur un autre port, définissez `CSAGENT_URL` avant de lancer FlowPortal (`set CSAGENT_URL=http://localhost:9090` sous Windows). Le voyant affiche « CSAgent arrêté » quand rien ne répond à cette adresse.

**3. Lancer un workflow**

Interface graphique (EEL, ouvre un navigateur : Chrome ou Edge sous Windows, tout navigateur sous Linux) :

```
python app.py          (Windows)          python3 app.py          (Linux / WSL)
```

L'interface comprend : une barre latérale (workflows et étapes avec leur état), le **graphe** du workflow
(calculé depuis `next` / `on_approve` / `on_reject`), le **détail de l'étape** (onglets Détails,
Entrées / Sorties, Historique), l'**éditeur YAML** (l'étape choisie est surlignée) et les **événements**
d'exécution. Au-dessus de 1400 px de large, YAML et événements sont côte à côte ; en dessous, ils
passent en onglets.

Accessibilité : texte de 13 à 15 px minimum (en `rem`, il suit la taille de texte du navigateur),
contrastes WCAG AA, état toujours indiqué par un libellé et un symbole (jamais la couleur seule),
navigation complète au clavier (la liste des étapes remplace le graphe), anneau de focus visible,
bouton « Approuver » qui prend le focus à la demande de validation, animations coupées si le système
demande « réduire les animations ».

ou en ligne de commande, sans interface (Windows : `python engine.py workflows\demo_report.yaml` ;
Linux : `python3 engine.py workflows/demo_report.yaml`) :

```
python engine.py workflows/demo_autofix.yaml
python engine.py workflows/demo_report.yaml
python engine.py workflows/demo_code_review.yaml
```

### Sous Linux

Même procédure, les scripts `.sh` font le travail des `.bat` — et **sans binaire** :
`python3 engine.py …` et `python3 app.py --mcp` remplacent l'exécutable `CSFlow`.

```bash
pip install -r requirements.txt
export ALBERT_API_KEY=ta-cle
./start_agent.sh                        # csagent --api puis l'interface (python3 app.py)
python3 engine.py workflows/demo_autofix.yaml
```

- `csagent` doit être dans le PATH (`.NET 10`, multiplateforme : binaire publié ou `dotnet`).
- Machine sans navigateur (serveur, SSH) : `CSFLOW_NO_BROWSER=1 python3 app.py` —
  l'URL s'affiche, vous l'ouvrez dans le navigateur de votre choix.
- Mode MCP : sans binaire à côté, `./start_csagent.sh` câble `mcp.json` en mode sources
  (`python3 app.py --mcp`, voir `mcp.linux.source.example`).

**Navigateur sous Linux / WSL.** CSFlow choisit dans cet ordre : un navigateur Chromium (`chromium`,
`google-chrome`, `microsoft-edge`, `brave-browser`…) en fenêtre d'application ; sous **WSL**, le navigateur de
Windows (`wslview` ou `explorer.exe`, `localhost` étant relayé vers WSL2) ; Firefox ; sinon le navigateur par
défaut, **sauf Epiphany / GNOME Web**, qui affiche « Page Unresponsive ». Si rien ne convient, CSFlow affiche
l'adresse `http://localhost:<port>/index.html` et la marche à suivre (`sudo apt install chromium`).
`CSFLOW_NO_BROWSER=1` n'ouvre rien : à vous d'ouvrir l'adresse ; `CSFLOW_PORT` fixe le port.

### Compiler un exécutable unique

| Windows | Linux / WSL |
|---|---|
| `build_nuitka.bat` → `build\FlowPortal.exe` | `./build_nuitka.sh` → `build/FlowPortal` |
| Prérequis : `pip install nuitka -r requirements.txt` et un compilateur C | Prérequis : `sudo apt install gcc patchelf`, puis `pip install nuitka -r requirements.txt` |

L'exécutable embarque l'interpréteur Python : aucun Python n'est à installer sur le poste qui l'utilise.
Il pèse environ 14 Mo sous Windows et 50 Mo sous Linux.

### Conventions des workflows (Windows et Linux)

- Les chemins sont **relatifs** au dossier CSFlow/ (`tmp/sales.csv`), jamais absolus (`C:\temp\...`, `/home/...`) :
  l'agent ne peut pas écrire en dehors de son dossier courant.
- Séparez les chemins par « / » : `tmp/sales.csv` fonctionne sur Windows comme sur Linux
  (un backslash dans un chemin devient un caractère du nom de fichier sous Linux).
- Les commandes `shell` tournent sous `cmd.exe` sur Windows et `bash` sous Linux :
  préférez des commandes portables (`git`, `python`) ; pour forcer un shell précis,
  utilisez le paramètre `shell` du nœud (`bash`, `sh`, `pwsh`).
- Dans le YAML, les commandes contenant `\` s'écrivent entre **quotes simples**
  (en quotes doubles, `\` serait interprété comme un échappement).
- **Les démos fournies sont portables** : chemins en `/` et nœud `python` pour tout ce qui dépend du système
  (comptage de lignes, tests, calculs). Seules des commandes identiques partout (`git`) restent dans des étapes
  `shell`. Ne chaînez pas avec `&` (sous `bash` il lance en arrière-plan) : utilisez `&&`.

### Écrire un workflow : quels mots-clés ai-je le droit d'utiliser ?

Le vocabulaire est défini à un seul endroit : le décorateur `@register(..., params={...})` de chaque
nœud (dossier `nodes/`), complété par les mots-clés communs de `schema.py`. Trois outils en découlent :

```
python engine.py --nodes                   # liste les types d'étape et leurs paramètres (REFERENCE.md = même contenu)
python engine.py --check "workflows/*.yaml"   # valide sans exécuter : types inconnus, clé mal orthographiée,
                                           # paramètre obligatoire absent, next / on_approve vers une étape inexistante,
                                           # {{variable}} qui ne correspond à rien. Chaque message donne la ligne.
python engine.py --schema > csflow.schema.json   # régénère le schéma JSON de l'éditeur
```

(Sous Linux, `python3` ; les `/` fonctionnent aussi sous Windows.)

- **Autocomplétion dans VS Code** : installer l'extension « YAML » (Red Hat). La première ligne de chaque
  workflow, `# yaml-language-server: $schema=../csflow.schema.json`, suffit : VS Code propose les types,
  les clés de l'étape en cours et affiche leur description au survol.
- **Contrôle automatique** : `python engine.py fichier.yaml` et l'interface valident le fichier avant de
  l'exécuter. Les erreurs bloquent le lancement, les avertissements (clé inconnue, variable vide) s'affichent
  dans le log.
- **Ajouter un type d'étape** : créer `nodes/mon_node.py` avec `@register("mon_type", summary="...", params={...})`,
  l'importer dans `nodes/__init__.py`, puis régénérer `REFERENCE.md` et `csflow.schema.json`.

### Confirmations de CSAgent (`Auto-approve: OFF`)

Sans `--yes`, CSAgent demande une confirmation avant chaque outil destructeur
(`write_file`, `edit_file`, ...) et **attend** `POST /api/confirm`. Le nœud `agent` répond :

- par défaut, la demande apparaît dans l'interface (barre **Approuver / Rejeter**) ou au terminal (`y/n`) ;
- avec `auto_confirm: true` sur l'étape (ou la variable d'environnement `CSFLOW_AUTO_CONFIRM=1`), elle est approuvée automatiquement ;
- ou lance CSAgent avec `--yes` (c'est ce que font `start_agent.bat` et `start_agent.sh`) : aucune confirmation n'est alors émise.

```yaml
- id: fix_with_agent
  type: agent
  auto_confirm: true        # équivalent de csagent --yes pour cette étape
  prompt: ...
```

Si CSAgent reste silencieux plus de 15 s, le log affiche `⏳ en attente de CSAgent…` ;
au-delà de `timeout` (180 s par défaut) l'étape échoue au lieu de rester bloquée.

### Démo pour un chef de projet : `copil_projet.yaml`

Workflow en français (14 étapes) : « Préparation du COPIL » pour un projet fictif au bord du dérapage.

| Étape | Qui travaille | Ce que ça démontre |
|---|---|---|
| Plan de projet, notes de réunion | Python (`file_write`) | en vrai : un export Jira / Excel / MS Project |
| Indicateurs de pilotage, statut RAG | **Python** (`shell`) | les chiffres (valeur acquise, CPI, dérive en jours et en €) sont calculés exactement, jamais par une IA |
| Analyse des risques, actions et décisions, rapport COPIL | **CSAgent** (`agent`) | lecture de notes libres, rédaction pour la direction, chaque chiffre repris des fichiers |
| Note d'escalade au sponsor | CSAgent, **seulement si le statut est ROUGE** (`skip_if`) | branche conditionnelle |
| Validation de la cheffe de projet | **Humain** (`human_approval`) | rien n'est diffusé sans accord ; refus = diffusion annulée |

Lancer : `python app.py` (`python3` sous Linux), choisir « Préparation du COPIL », cliquer sur Run. Livrables dans `tmp/copil/`.
La date de référence (`date_reference`) est fixée au 16/10/2026 pour que la démo soit reproductible ; la modifier dans le YAML pour rejouer à une autre date.

---

## Ce que vous verrez

Exemple de sortie en ligne de commande (`python engine.py workflows\demo_autofix.yaml`). Les messages des
étapes (`Written … chars`, la réponse de l'agent) sont ceux produits par le programme.

```
╔══════════════════════════════════════════════════════════╗
║  🔧  auto-fix-demo                                       ║
╚══════════════════════════════════════════════════════════╝

────────────────────────────────────────────────────────────────
  [1/5] create_broken_script  (file_write)
  ✓  Written 312 chars → tmp/broken.py

────────────────────────────────────────────────────────────────
  [2/5] run_script  (python)
  ✗  ZeroDivisionError: division by zero ⏎ …

────────────────────────────────────────────────────────────────
  [3/5] fix_with_agent  (agent)
  💭 There are two bugs: compute_average([]) and a typo 'totla'.
  🔧 read_file  {"path": "tmp/broken.py"}
  ✓  # Sales report…
  🔧 write_file {"path": "tmp/broken.py", "content": "…"}
  ✓  written

────────────────────────────────────────────────────────────────
  [4/5] run_script  (python)
  ✓  Average revenue :  11,175.00 ⏎ Total revenue   :  44,700.00

────────────────────────────────────────────────────────────────
  [5/5] done  (end)
  Script corrigé et vérifié ✓ (exécuté 2 fois)

  Sortie :
  Average revenue :  11,175.00
  Total revenue   :  44,700.00

────────────────────────────────────────────────────────────────
  ✅  Workflow complete.
```

---

## Comment ça marche

```
workflow.yaml
     │
     ▼
 engine.py ── résout les {{variables}} ── confie l'étape au bon nœud
     │
     ├── file_write / file_read    →  Python pathlib
     ├── shell                     →  Python subprocess
     ├── python                    →  interpréteur embarqué (aucun Python à installer)
     ├── http_get / http_post      →  Python urllib
     ├── transform                 →  Python eval (restreint)
     ├── log / end                 →  affichage, fin du workflow
     ├── human_approval            →  pause jusqu'à la décision d'un humain
     └── agent                     →  CSAgent POST /api/chat  (flux SSE)
                                           ↑
                                     moteur de raisonnement en C#
                                     lit des fichiers, lance des commandes,
                                     réécrit les corrections sur le disque
```

Le nœud `agent` distingue CSFlow d'un simple script shell. Il reçoit l'instruction (dont les variables
sont déjà résolues) et raisonne seul pour y répondre — lire des fichiers, lancer des commandes,
réécrire du code — tout en renvoyant au terminal chaque réflexion et chaque appel d'outil.

---

## Référence des nœuds

| Type | Rôle | Paramètres principaux |
|---|---|---|
| `file_read` | Lire un fichier | `path` |
| `file_write` | Écrire un fichier (crée les dossiers) | `path`, `content` |
| `shell` | Lancer une commande shell | `cmd`, `timeout`, `shell` |
| `python` | Exécuter un script Python avec l'interpréteur embarqué | `script` ou `code`, `args`, `cwd`, `timeout` |
| `http_get` | Requête HTTP GET | `url`, `headers`, `timeout` |
| `http_post` | Requête HTTP POST | `url`, `body`, `headers`, `timeout` |
| `agent` | Étape de raisonnement confiée à CSAgent | `prompt`, `csagent_url`, `csagent_key`, `timeout`, `auto_confirm`, `output_schema` |
| `transform` | Expression Python | `expression` |
| `human_approval` | Pause jusqu'à l'accord ou au refus d'un humain | `message` (avec `on_approve` / `on_reject`) |
| `workflow` | Exécuter un autre workflow comme une étape | `path`, `inputs` |
| `route` | Faire choisir l'étape suivante par CSAgent, parmi des branches déclarées | `question`, `choices`, `default` |
| `parallel` | Exécuter plusieurs étapes indépendantes en même temps | `branches`, `max_workers` |
| `log` | Afficher un message | `message`, `level` |
| `end` | Terminer le workflow | `message` |

La liste complète et à jour : `python engine.py --nodes`, ou `REFERENCE.md`.

---

## Syntaxe d'un workflow

```yaml
name: mon-workflow

steps:

  - id: fetch                     # référencé par {{fetch.output}}
    type: http_get
    url: "https://api.example.com/data"

  - id: process
    type: agent
    skip_if: "{{fetch.status_code}} != 200"   # étape ignorée si la condition est vraie
    prompt: |
      Analyse ces données : {{fetch.body}}
      Écris un résumé dans tmp/summary.md.

  - id: read_back
    type: file_read
    path: "tmp/summary.md"

  - id: show
    type: log
    message: "{{read_back.output}}"
```

### Variables intégrées

| Jeton | Valeur |
|---|---|
| `{{today}}` | Date du jour — `2026-10-16` |
| `{{now}}` | Date et heure — `2026-10-16T13:45:00` |
| `{{env.MA_VAR}}` | Variable d'environnement |

### Champs de sortie d'une étape

Chaque nœud renvoie au moins `output` et `status`. Champs propres à chaque nœud :

| Nœud | Champs supplémentaires |
|---|---|
| `shell`, `python` | `stdout`, `stderr`, `returncode` (entier) |
| `http_get` / `http_post` | `body`, `status_code` (entier) |
| `file_read` | `content` (alias de `output`) |
| `file_write` | `path` |
| `agent` | `thoughts` ; `data` (objet JSON vérifié) avec `output_schema` |
| `transform` | `value` (valeur Python brute) |
| `workflow` | `steps` (résultats des étapes du sous-workflow) |
| `route` | `choix` (l'étape choisie, comme `output`), `raison`, `thoughts` |
| `parallel` | un champ par branche, avec tous ses résultats : `{{collecte.paris.output}}` |

Un gabarit peut descendre dans un champ qui contient un dictionnaire ou une liste : on enchaîne les clés et les
index de liste (à partir de 0) avec des points, comme `{"var": "…"}` dans `next_if`.

```yaml
- id: analyse
  type: transform
  expression: "{'categorie': 'bug', 'tags': ['ui', 'urgent']}"
- id: resume
  type: log
  message: "{{analyse.value.categorie}} ({{analyse.value.tags.0}})"   # bug (ui)
```

- Un chemin absent (clé ou index qui n'existe pas) donne une chaîne vide, comme un champ absent.
- Dans un texte (`message`, `prompt`, `cmd`…), un dictionnaire ou une liste est rendu en JSON compact :
  `{{analyse.value.tags}}` donne `["ui","urgent"]`. Les nombres et les textes sont rendus comme avant.
- Dans `skip_if` et `transform`, la valeur reste une valeur Python : `len({{analyse.value.tags}})` vaut `2`.

### `output_schema` : une réponse d'agent vérifiée

Pour router sur la réponse d'une étape `agent`, ou en réutiliser des champs, décrivez l'objet JSON attendu :
```yaml
- id: analyse
  type: agent
  prompt: "Classe ce ticket : {{ticket}}"
  output_schema:
    type: object
    required: [categorie, urgence]
    properties:
      categorie: {enum: [bug, demande, question]}
      urgence:   {type: integer, minimum: 1, maximum: 5}
  next_if:
    - when: {">=": [{"var": "analyse.data.urgence"}, 4]}
      goto: escalade
    - goto: file_normale
```

- La demande de répondre en JSON est ajoutée au prompt : inutile de l'écrire. L'objet vérifié est dans `data` :
  `{{analyse.data.categorie}}`. `output` garde le texte complet de la réponse.
- Si la réponse n'est pas conforme, CSAgent est relancé **une fois** avec la liste des erreurs. Au second échec,
  l'étape est en erreur (`continue_on_error` s'applique).
- Mots-clés gérés : `type` (`object`, `string`, `integer`, `number`, `boolean`, `array`), `required`, `properties`,
  `enum`, `minimum`, `maximum`, `items`. `description` est transmis à CSAgent : utile pour préciser un champ.
- `--check` signale un schéma mal écrit. Mettez `"yes"`, `"no"`, `"on"`, `"off"` entre guillemets : YAML les lit
  sinon comme `true` ou `false`.

Exemple complet : `workflows/demo_classement.yaml`.

### `workflow` : un workflow comme étape

Pour ne pas recopier des étapes communes, placez-les dans leur propre fichier et appelez-le :
```yaml
- id: paris
  type: workflow
  path: weather-ville.yaml                      # relatif au dossier de ce fichier
  inputs: {ville: paris, latitude: "48.8566", longitude: "2.3522"}
- id: suite
  type: log
  message: "{{paris.output}} : {{paris.steps.recuperer.status_code}}"
```

- `inputs` remplace les valeurs du bloc `inputs` du sous-workflow. Il ne voit rien d'autre du parent.
- `output` est le message de son étape `end` (vide sans étape `end`) ; `steps.<id>` donne le résultat de chacune de
  ses étapes.
- Une erreur du sous-workflow met l'étape en erreur (`continue_on_error` s'applique). **Arrêter** l'arrête aussi.
- Seul `path` part du dossier du fichier appelant. Les chemins de `file_read`, `file_write`… restent relatifs au
  dossier de travail, dans le sous-workflow comme ailleurs.
- `{{run_id}}` est propre à chaque workflow : pour écrire dans le même dossier que le parent, passez-le dans `inputs`.
- `path` ne peut pas contenir de `{{variable}}`. Un appel circulaire, un fichier absent ou plus de 3 niveaux sont refusés ;
  `--check` les signale avant l'exécution.

Exemples complets : `evolution-graphe/04-sous-workflow/exemples/parent.yaml`, et `workflows/weather-2.yaml`, qui appelle
dix fois `workflows/weather-ville.yaml`.

### `route` : CSAgent choisit la suite

CSAgent répond à une question par l'une des branches déclarées, et le workflow y va :
```yaml
- id: aiguillage
  type: route
  question: "Quel traitement pour cette demande ? {{demande}}"
  choices:                                      # id d'étape : quand la choisir
    recherche_doc: "question sur la documentation ou une procédure"
    humain: "demande ambiguë ou sensible"
  default: humain
```

- CSAgent ne peut répondre que par l'un des `choices` : il ne crée ni étape, ni lien. La description aide au choix.
- Une réponse hors liste est redemandée **une fois**. Au second échec, le workflow va à `default` avec un avertissement,
  sans s'arrêter. Sans `default`, c'est le premier choix.
- CSAgent injoignable reste une erreur : le workflow s'arrête, ou va à `default` avec `continue_on_error`.
- `{{aiguillage.raison}}` donne la raison du choix. Elle s'affiche aussi au survol de la flèche suivie, dans le graphe
  d'un lancement passé.
- `next` et `next_if` sont sans effet sur cette étape. Pour router sur une valeur calculée (urgence, montant…),
  préférez `output_schema` et `next_if` : la règle est alors écrite dans le workflow.

Exemple complet : `workflows/tri_demandes.yaml`.

### `parallel` : plusieurs étapes en même temps

Des appels indépendants (API, commandes, outils MCP) n'ont pas besoin de s'attendre :

```yaml
- id: collecte
  type: parallel
  max_workers: 5                                # facultatif ; défaut : toutes les branches, 4 au plus
  branches:
    paris: {type: http_get, url: "https://api.exemple.fr/paris"}
    lyon: {type: http_get, url: "https://api.exemple.fr/lyon"}
- id: suite
  type: log
  message: "{{collecte.paris.output}} / {{collecte.lyon.status_code}}"
```

- Une branche est **une seule étape**. `human_approval`, `user_input`, `route`, `parallel` et `end` y sont interdits.
- Une branche peut être un **agent** : voir [Plusieurs agents en même temps](#plusieurs-agents-en-même-temps).
- Pour enchaîner plusieurs étapes dans une branche, appelez un sous-workflow (`type: workflow`). Il ne doit contenir, à aucun
  niveau, d'étape `human_approval`, `user_input`, `agent` ou `route`.
- Si une branche échoue, les autres vont jusqu'au bout, puis l'étape est en erreur ; sa sortie dit lesquelles ont échoué.
  `continue_on_error`, `skip_if`, `next`, `set`… s'écrivent sur l'étape `parallel`, pas dans une branche.
- Une branche ne voit pas le résultat des autres.
- **Arrêter** tue les scripts et commandes en cours ; une requête HTTP ou un appel MCP déjà parti se termine d'abord.
- À la reprise d'un lancement, une étape `parallel` interrompue est refaite en entier.

Exemple complet : `workflows/weather-2.yaml`, qui appelle `workflows/weather-ville.yaml` pour dix villes en même temps.

#### Plusieurs agents en même temps

```yaml
- id: revue
  type: parallel
  continue_on_error: true                       # facultatif : la synthèse se fait même s'il manque un avis
  branches:
    securite:   {type: agent, prompt: "Relis {{fichier}} : failles de sécurité."}
    lenteurs:   {type: agent, prompt: "Relis {{fichier}} : lenteurs."}
    lisibilite: {type: agent, prompt: "Relis {{fichier}} : clarté du code."}
- id: synthese
  type: agent
  prompt: |
    Réunis ces avis, du plus grave au moins grave. {{revue.output}}
    Sécurité : {{revue.securite.output}}
    Lenteurs : {{revue.lenteurs.output}}
    Lisibilité : {{revue.lisibilite.output}}
```

- Chaque branche a son propre CSAgent, lancé pour elle et arrêté dès qu'elle est finie. Il ne connaît que son instruction : ni la
  conversation du portail, ni les autres branches.
- Il est **en lecture seule** : il lit les fichiers et le web, mais CSAgent bloque tout ce qui modifie quelque chose. Faites écrire
  le résultat par une étape suivante. Il faut **CSAgent 0.9.24** ou plus récent.
- **Trois agents au plus** travaillent en même temps, même avec un `max_workers` plus grand ; les autres attendent leur tour.
- `output_schema` fonctionne comme ailleurs : `{{revue.securite.data.gravite}}`. `csagent_url` et `csagent_key` sont refusés.
- Dans le portail et le chat, chaque agent au travail montre sa dernière réflexion et l'outil qu'il utilise.
- Le journal d'un agent en échec est gardé dans `tmp/agents/`.

Exemple complet : `workflows/revue_parallele.yaml`. Quand s'en servir, et comment écrire les instructions :
[docs/agents-paralleles.md](docs/agents-paralleles.md).

### `skip_if`

Toute étape peut être ignorée selon une condition :
```yaml
skip_if: "{{prev.returncode}} == 0"
skip_if: "{{fetch.status_code}} == 404"
```

### `continue_on_error`

Mettez `true` pour que le workflow continue même si l'étape échoue :
```yaml
- id: first_attempt
  type: shell
  cmd: "python script.py"
  continue_on_error: true
```

### `max_visits` et `on_max_visits`

Une boucle (un `next` ou un `next_if` qui revient en arrière) se borne étape par étape :
```yaml
- id: corriger
  type: agent
  max_visits: 3            # 3 passages au plus
  on_max_visits: abandon   # au passage de trop, aller ici (sinon le workflow s'arrête en erreur)
  prompt: "Corrige : {{tester.output}}"
  next: tester
```

- `{{corriger.visits}}` (ou `{"var": "corriger.visits"}` dans `next_if`) donne le nombre de passages, une étape
  ignorée par `skip_if` comprise. Le passage de trop n'exécute pas l'étape et n'est pas compté.
- `--check` avertit quand une étape `agent` est dans une boucle que rien ne limite.
- Sans `max_visits`, le seul garde-fou reste la limite globale de 500 étapes par lancement.

### `state` et `set` : des variables qui survivent aux boucles

Le résultat d'une étape est remplacé à chaque passage. Pour garder une valeur d'un passage à l'autre, déclarez une
variable en tête du fichier et mettez-la à jour avec `set` sur n'importe quelle étape :
```yaml
state:
  erreurs: {type: list, reduce: append}        # chaque passage ajoute un élément
  corrige: {type: boolean, default: false}
steps:
  - id: executer
    type: python
    script: tmp/broken.py
    continue_on_error: true
    set:
      erreurs: "{{executer.output}}"
      corrige: {"==": [{"var": "executer.returncode"}, 0]}
    next_if:
      - when: {"var": "state.corrige"}
        goto: fin
      - goto: corriger
  - id: corriger
    type: agent
    max_visits: 3
    prompt: "Erreurs successives : {{state.erreurs}}. Corrige tous les bogues."
    next: executer
```

| `type` | Valeur de départ sans `default` | Règles de fusion (`reduce`) |
|---|---|---|
| `string` | `""` | `replace` |
| `integer`, `number` | `0` | `replace`, `add` (additionne) |
| `boolean` | `false` | `replace` |
| `list` | `[]` | `replace`, `append` (ajoute **un** élément) |
| `dict` | `{}` | `replace`, `merge` (fusionne les clés du premier niveau) |

- Sans `reduce`, la règle est `replace`. Une valeur de `set` est un texte avec des `{{gabarits}}`, une valeur YAML, ou une
  règle JsonLogic (dictionnaire dont la seule clé est un opérateur, comme `==`, `+`, `max` ou `count`).
- Lecture : `{{state.erreurs}}` (une liste est rendue en JSON), `{{state.erreurs.0}}`, `{"var": "state.corrige"}`.
- `set` s'applique après l'étape, avec les valeurs d'avant l'étape. Une étape ignorée ne l'applique pas, une étape en
  erreur seulement avec `continue_on_error`.
- La valeur est convertie dans le type déclaré (`"3"` devient `3`). Si c'est impossible, l'étape est en erreur ; avec
  `continue_on_error`, le workflow continue avec un avertissement et les variables ne changent pas.
- L'état est propre à chaque workflow. Un parent lit celui d'un sous-workflow avec `{{appel.steps.state.nom}}`.
- Dans un workflow qui a un bloc `state`, aucune étape ni entrée ne peut s'appeler `state`.

Exemple complet : `evolution-graphe/05-variables-etat/exemples/historique_erreurs.yaml`.

---

## Fichiers

```
workflow/
├── app.py                   ← interface EEL (python app.py) ; mode MCP : app.py --mcp
├── engine.py                ← exécuteur de workflows (--check, --nodes, --schema)
├── mcp_server.py            ← serveur MCP (stdio) : CSAgent lance et suit les workflows
├── sortie_structuree.py     ← réponse JSON vérifiée d'un agent (output_schema)
├── console.py               ← affichage dans le terminal, branches comprises
├── etat.py                  ← variables d'état (state, set) : types, conversions, règles de fusion
├── sauvegarde.py            ← état d'un lancement (state.json) et règles de reprise
├── masquage.py              ← valeurs secrètes remplacées par *** (historique, sauvegardes)
├── schema.py                ← vocabulaire du YAML : validation, aide, schéma JSON
├── csflow.schema.json       ← schéma pour l'autocomplétion VS Code (généré)
├── REFERENCE.md             ← liste des types et paramètres (générée)
├── CSFLOW_LLM_GUIDE.md      ← guide destiné aux assistants IA qui écrivent des workflows
├── start_agent.bat / .sh    ← lance CSAgent (API) puis CSFlow, depuis ce dossier
├── start_csagent.bat / .sh  ← mode MCP : worker CSAgent + CSAgent interactif qui pilote CSFlow
├── mcp.json.example         ← config MCP (Linux, exe) ; mcp.windows.*.example, mcp.linux.source.example
├── library/                 ← workflows prêts à l'emploi proposés sur l'accueil du chat (copiés en brouillon)
├── build_nuitka.bat / .sh   ← compilation en exécutable unique
├── skills/                  ← skills CSAgent « CSFlow Workflows » et « CSFlow Workflow Authoring » (csflow.md, csflow-create-workflow.md, INDEX.md)
├── tests/mcp_smoke.py       ← test du serveur MCP, sans CSAgent
├── ui/index.html            ← interface (Umai embarqué, aucun CDN)
├── nodes/
│   ├── __init__.py          ← registre des nœuds
│   ├── file_node.py
│   ├── shell_node.py
│   ├── python_node.py       ← interpréteur embarqué
│   ├── http_node.py
│   ├── agent_node.py        ← intégration CSAgent (flux SSE)
│   ├── log_node.py
│   ├── transform_node.py
│   ├── workflow_node.py     ← sous-workflows (étape workflow)
│   ├── route_node.py        ← choix de la suite par CSAgent (étape route)
│   └── parallel_node.py     ← étapes exécutées en même temps (étape parallel)
├── workflows/
│   ├── copil_projet.yaml    ← DÉMO CHEF DE PROJET : préparation d'un COPIL (en français)
│   ├── demo_autofix.yaml    ← corrige un script cassé
│   ├── demo_classement.yaml ← classe un ticket (output_schema) puis route sur l'urgence
│   ├── tri_demandes.yaml    ← aiguille une demande (route) : code, procédure ou humain
│   ├── weather-2.yaml       ← météo de dix villes interrogées en même temps (parallel)
│   ├── revue_parallele.yaml ← trois agents relisent un fichier en même temps, puis une synthèse
│   ├── demo_report.yaml     ← analyse un CSV → rapport markdown
│   ├── demo_code_review.yaml← inspection + validation humaine + correction
│   └── dev_fix_tests.yaml   ← tests → CSAgent corrige → re-test → validation → commit
├── tmp/                     ← les workflows y écrivent leurs fichiers
└── requirements.txt         ← pyyaml + eel
```

---

## Prérequis

- Python 3.10 ou plus récent et `pip install -r requirements.txt` (pyyaml + eel) **pour lancer depuis les sources** ;
  inutile avec l'exe compilé (`build_nuitka.bat`), qui embarque l'interpréteur (voir le nœud `python`).
  Pour le seul mode MCP depuis les sources, PyYAML suffit.
- [CSAgent](https://github.com/artydev/CSAgent) lancé avec `--api --yes` (c'est ce que fait `start_agent.bat`).
- Une clé `ALBERT_API_KEY` (ou n'importe quel point d'accès compatible OpenAI via `--endpoint`).

## Workflow développeur : `dev_fix_tests.yaml`

Lance les tests d'un petit projet (dépôt git dans `tmp/devfix`), laisse CSAgent corriger le code
sans toucher aux tests, relance les tests, affiche `git diff --stat`, puis committe seulement
après votre validation (rejet : `git checkout`). Pour votre code, changez `inputs.project` et la
commande de test (`python -m unittest`).

## Disposition réglable

Les panneaux de l'interface se règlent à la souris comme au clavier (les réglages sont mémorisés dans le navigateur) :

- **Poignées** entre le graphe et les panneaux du bas (hauteur) et entre « Éditeur YAML » et « Événements » (largeur, écrans ≥ 1400 px). Souris : glisser. Clavier : Tab jusqu'à la poignée, puis flèches (2 %), Maj + flèches (10 %), Début / Fin (limites). Entrée ou double-clic : taille par défaut.
- **Masquer le détail** : le bouton à gauche de « Lancer le workflow » cache le panneau de détail de l'étape (à droite) pour donner plus de place au graphe. Le choix est mémorisé.
- **Agrandir** sur chaque panneau (graphe, YAML, événements) : il occupe toute la zone centrale. Échap ou « Restaurer » revient à la disposition normale.

## Console de développement du navigateur

Dans l'application, F12, Ctrl+Maj+I / J / C, Ctrl+U et le clic droit (« Inspecter ») sont désactivés. Ce confort d'usage n'est pas une protection : la page reste accessible dans un onglet normal du navigateur. Pour les réactiver (débogage de l'interface) :

```
set CSFLOW_DEBUG=1            (Windows)        export CSFLOW_DEBUG=1      (Linux / WSL)
python app.py                                  python3 app.py
```

## Scripts Python sans Python installé : le nœud `python`

Les scripts intégrés aux workflows (`file_write` d'un `.py`, puis exécution) n'ont plus besoin de
Python sur le poste : le nœud `python` les exécute avec l'interpréteur **embarqué dans l'exe**.

```yaml
- id: indicateurs
  type: python
  script: 'tmp/copil/kpi.py'            # ou  code: |  (Python inline) ; « / » marche sous Windows et Linux
  args: ['tmp/copil/taches.csv', '{{date_reference}}']
  # cwd: 'tmp/projet'   timeout: 60
```

Sorties identiques à `shell` : `output`, `stdout`, `stderr`, `returncode`. Dans l'exe compilé, CSFlow
se relance lui-même (`FlowPortal.exe --csflow-python …`, `./FlowPortal --csflow-python …` sous Linux), ce qui donne isolation et `timeout`.

Limites : seuls les modules de la bibliothèque standard listés dans `build_nuitka.bat` / `build_nuitka.sh`
(`--include-module`) sont disponibles — ajoutez-y les vôtres — et pas de `pip install` à l'exécution.
Les démos `copil_projet`, `demo_autofix` et `dev_fix_tests` utilisent ce nœud ; `shell` reste là
pour les autres commandes (git, etc.).

**CSAgent et Python :** l'agent exécute ses propres commandes (`sh`) et ne voit pas l'interpréteur embarqué.
Sur un poste sans Python, un agent qui tente `python` ou `py` échoue. Dans les prompts des étapes
`agent`, interdisez-lui d'exécuter du code (« n'exécute rien, utilise read_file/edit_file ») : c'est
l'étape `python` du workflow qui relance le script et rapporte le résultat.

## Client MCP : appeler un serveur MCP depuis un workflow (sans CSAgent)

Les étapes `mcp_tools` (lister les outils) et `mcp_call` (appeler un outil) parlent MCP directement, en bibliothèque standard : rien à installer. Les serveurs se déclarent **par leur nom** dans `mcp.json`, au même format que `csagent --mcp-config` (voir `mcp.client.example`) : transport stdio (`command`, `args`) ou HTTP (`url`, `headers`), `${VARIABLE}` pour les secrets.

```yaml
- id: lire
  type: mcp_call
  server: fichiers
  tool: read_text_file
  arguments:
    path: "tmp/rapport.txt"
  save_as: tmp/mcp/rapport.txt
```

Un workflow ne peut désigner qu'un serveur déclaré (il ne lance pas de commande de son choix), la connexion est partagée par les étapes puis fermée à la fin, et le résultat d'un outil reste une donnée (à relire par un agent depuis un fichier). Détails dans `REFERENCE.md`. Exemple complet : `workflows/goal_football.yaml` (football, serveur MCP de GOAL API ; copier `mcp.goal.example` en `mcp.json` et définir `GOAL_API_KEY`).

## Mode MCP : CSAgent lance vos workflows (`FlowPortal --mcp`)

`FlowPortal --mcp` démarre CSFlow **sans interface**, comme serveur MCP (stdio). CSAgent, en mode terminal
normal, peut alors lister, vérifier et exécuter vos workflows, et vous rendre compte du résultat.

```
Vous ──► CSAgent interactif (sans --yes) ──MCP──► FlowPortal --mcp ──► moteur ──► (étapes agent) ──► CSAgent worker --api :8080
```

### Mise en route (exe compilé, Windows)

Au premier lancement, l'exe crée à côté de lui `workflows\`, `tmp\`, `csflow.schema.json`, `CSFLOW_LLM_GUIDE.md` et `REFERENCE.md` (sans jamais écraser un fichier existant). Donnez le guide LLM à votre assistant pour qu'il écrive des workflows corrects.

1. Compilez avec `build_nuitka.bat` : `build\` contient `FlowPortal.exe`, `start_agent.bat`, `start_csagent.bat`,
   `mcp.windows.exe.example` et le dossier `skills\`.
2. Dans `build\` :
   ```
   set ALBERT_API_KEY=votre-clé
   set MODEL=nom-du-modèle        (facultatif : sinon routage automatique de CSAgent)
   start_csagent.bat
   ```
   Au premier lancement le script crée `mcp.json` (à partir de `mcp.windows.exe.example`), démarre le
   **worker** `csagent --api` (port 8080, mémoire neuve `csflow_worker_<date>` à chaque lancement) puis le CSAgent interactif avec
   `--mcp-config mcp.json`. Fermer CSAgent arrête le worker.
3. Dans CSAgent : « Liste les workflows CSFlow », « Vérifie demo_report », « Lance demo_report ».
   Chaque appel MCP vous est demandé (CSAgent interactif lancé sans `--yes`).

Autres cas : depuis les sources, les scripts choisissent la bonne config MCP — sous Windows,
`start_csagent.bat` copie `mcp.windows.source.example` (`python.exe app.py --mcp`) ; sous Linux,
`./start_csagent.sh` copie `mcp.json.example` (`./FlowPortal --mcp`) si l'exe est à côté, sinon
`mcp.linux.source.example` (`python3 app.py --mcp`).
CSAgent lit les skills `skills/csflow.md` (lancer un workflow) et `skills/csflow-create-workflow.md` (en écrire un : `name:` renseigné, fichiers produits sous `output/{{run_id}}/`, validation par `csflow_check`) depuis son dossier de travail : lancez-le depuis le dossier de CSFlow.

### Linux/WSL sans l'exe (depuis les sources)

Sous Linux, Python est en général déjà installé : inutile de compiler l'exe. CSAgent lance alors
`python3 app.py --mcp` au lieu de `./FlowPortal --mcp` ; le serveur MCP est le même.

- **Prérequis :** `python3` (3.10 ou plus récent) et PyYAML (`sudo apt install python3-yaml`, ou `pip install pyyaml`
  dans un environnement virtuel). `eel` n'est **pas** nécessaire pour le mode MCP, seulement pour l'interface.
- **Lancer :** depuis le dossier de CSFlow, `./start_csagent.sh`. Sans `./FlowPortal` mais avec `app.py`, le script crée
  `mcp.json` à partir de `mcp.linux.source.example` et vérifie `python3` et PyYAML.
- **Fichiers :** `workflows/` et `tmp/` sont dans le dossier des sources, à côté de `app.py`. Le nœud `python`
  utilise alors le `python3` du système au lieu de l'interpréteur embarqué.
- Le worker CSAgent (`--api`, port 8080) reste nécessaire pour les étapes `agent`.

### Les quatre outils

| Outil | Rôle |
|---|---|
| `csflow_list` | liste les workflows de `workflows/` (`needs_human`, `uses_agent`, nombre d'étapes) et le dossier de travail `cwd` |
| `csflow_check` | valide un workflow sans l'exécuter (`ok`, `errors`, `warnings`, `issues`) |
| `csflow_run` | valide puis lance un workflow ; attend au plus 55 s ; renvoie l'état |
| `csflow_status` | état d'un run (le dernier par défaut) ; attend au plus 55 s qu'il change |

États d'un run : `running`, `done`, `error`. Un run en erreur renvoie `failed_step` (id, code retour, sortie).
`csflow_run` répond `started: false` avec la raison si le workflow est invalide ou si un autre run est en cours.

### Garde-fous

- seuls les fichiers du dossier `workflows/` sont accessibles (aucun chemin, aucun `..`) ;
- un seul workflow à la fois ;
- un workflow contenant `human_approval` est **refusé** : à lancer depuis l'interface, où vous approuvez ;
- CSAgent coupe un appel MCP à 60 s : `csflow_run` et `csflow_status` rendent donc la main après 55 s au plus
  (`running`), et CSAgent rappelle `csflow_status` jusqu'à `done` ou `error` ;
- le CSAgent interactif n'est pas lancé avec `--yes` : chaque appel MCP vous est demandé.

**Limite à connaître :** les étapes `shell` et `python` d'un workflow ne passent pas par le filtre de
commandes de CSAgent, et un agent pourrait écrire un workflow. Ne confiez à ce mode que des workflows
et un dossier de confiance.

### Vérifier

- Sans CSAgent : `python tests\mcp_smoke.py` (Windows) ou `python3 tests/mcp_smoke.py` (Linux) (19 contrôles, doit finir par `TOUT EST OK`).
- Exe compilé : un exe sans console n'écrit rien dans `cmd` ; testez-le avec des tubes (voir `tests/mcp_smoke.py`
  pour le protocole), ou directement depuis CSAgent.

## Licence

MIT, voir [LICENSE](LICENSE).

<img width="1217" height="787" alt="image" src="https://github.com/user-attachments/assets/b8e047c0-e934-49e6-bc67-6bff150c9c93" />

