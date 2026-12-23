# Référence du YAML CSFlow
_Générée par `python engine.py --nodes --md` à partir des `@register` de `nodes/`._

## Fichier

- `name` : nom du workflow (affiché dans l'interface)
- `description` : description du workflow
- `category` : catégorie du workflow (texte libre) : sert à filtrer et regrouper les cartes du portail
- `inputs` : variables d'entrée, utilisables dans tout le workflow avec {{nom}}
- `state` : variables d'état, qui gardent leur valeur d'un passage de boucle à l'autre : {nom: {type, reduce, default}} ; mises à jour par « set » sur une étape, lues avec {{state.nom}}
- `steps` *(obligatoire)* : liste des étapes

## Mots-clés de toute étape

- `id` *(obligatoire)* : identifiant unique de l'étape ; son résultat s'utilise avec {{id.output}}
- `type` *(obligatoire)* : type d'étape (liste : python engine.py --nodes)
- `description` : libellé affiché dans l'interface
- `skip_if` : expression Python ; si elle est vraie, l'étape est ignorée. Ex : "'{{statut.output}}' != 'ROUGE'"
- `skip_if_logic` : règle JsonLogic (jsonlogic.com) ; si elle est vraie, l'étape est ignorée. Les données sont les résultats des étapes. Ex : {"!=": [{"var": "statut.output"}, "ROUGE"]}
- `next_if` : routage JsonLogic : liste de branches {when: <règle>, goto: <id>}, la première vraie gagne ; une branche sans « when » est la branche par défaut ; aucune ne convient -> « next » ou l'étape suivante de la liste
- `continue_on_error` : true = le workflow continue même si l'étape échoue
- `next` : id de l'étape suivante (défaut : l'étape suivante dans la liste)
- `max_visits` : nombre maximal de passages sur l'étape (entier ≥ 1), pour borner une boucle ; au passage de trop, l'étape n'est pas exécutée : le workflow va à « on_max_visits », sinon il s'arrête en erreur. Le nombre de passages se lit avec {{id.visits}}
- `on_max_visits` : id de l'étape où aller quand « max_visits » est atteint (au lieu d'arrêter le workflow en erreur)
- `set` : variables d'état à mettre à jour après l'étape : {nom: valeur}, noms déclarés dans « state » ; une valeur peut contenir des {{variables}} ou être une règle JsonLogic
- `on_approve` : human_approval : id de l'étape suivante si approuvé
- `on_reject` : human_approval : id de l'étape suivante si rejeté

### Variables d'état (`state`)

- `type` *(obligatoire)* : `string`, `integer`, `number`, `boolean`, `list` ou `dict`
- `reduce` : règle de fusion appliquée par `set` : `replace` (défaut, tous les types), `append` (`list`, ajoute un élément), `add` (`integer`, `number`), `merge` (`dict`, premier niveau)
- `default` : valeur de départ (défaut : `""`, `0`, `false`, `[]` ou `{}` selon le type)
- `description` : à quoi sert la variable

## Types d'étape (valeurs de `type:`)


### agent
Envoie une instruction à CSAgent et suit son raisonnement en direct ; sortie : sa dernière réponse.

- `prompt` *(obligatoire)* : instruction en langage naturel envoyée à CSAgent
- `csagent_url` : URL de CSAgent (défaut : le CSAgent lancé par FlowPortal, sinon la variable d'environnement `CSAGENT_URL`, sinon http://localhost:8080)
- `csagent_key` : clé d'API (défaut demo-secret)
- `timeout` : secondes sans donnée avant abandon (défaut 180)
- `auto_confirm` : true = approuver automatiquement les demandes de confirmation de CSAgent
- `output_schema` : schéma (sous-ensemble de JSON Schema : type, required, properties, enum, minimum, maximum, items) de l'objet JSON que CSAgent doit renvoyer ; l'objet vérifié se lit avec {{id.data.champ}}

### end
Termine le workflow (étape finale, aucune étape ne peut la suivre).

- `message` : message affiché à la fin du workflow

### file_read
Lit un fichier texte ; sortie : output (le contenu).

- `path` *(obligatoire)* : chemin du fichier à lire (relatif au dossier workflow)

### file_write
Écrit (ou remplace) un fichier texte ; les dossiers manquants sont créés.

- `path` *(obligatoire)* : fichier à écrire (les dossiers sont créés)
- `content` *(obligatoire)* : texte à écrire

### http_get
Requête HTTP GET ; sorties : body, status_code.

- `url` *(obligatoire)* : adresse à appeler
- `headers` : en-têtes HTTP (dictionnaire)
- `timeout` : secondes avant abandon (défaut 30)

### http_post
Requête HTTP POST ; sorties : body, status_code.

- `url` *(obligatoire)* : adresse à appeler
- `body` : corps de la requête
- `headers` : en-têtes HTTP (dictionnaire)
- `timeout` : secondes avant abandon (défaut 30)

### human_approval
Met le workflow en pause jusqu'à ce qu'un humain approuve ou rejette.

- `message` : question posée à l'humain (défaut « Approve to continue? »)

### log
Affiche un message dans la console et dans le log de l'interface.

- `message` *(obligatoire)* : texte affiché (accepte les {{variables}})
- `level` : info | success | warn | error (défaut info)

### mcp_call
Appelle un outil d'un serveur MCP déclaré dans mcp.json (sans CSAgent) ; sortie : le texte rendu par l'outil.

- `server` *(obligatoire)* : nom du serveur dans le fichier de configuration (clé mcpServers)
- `tool` *(obligatoire)* : nom de l'outil à appeler
- `arguments` : arguments de l'outil : un objet YAML (les {{...}} sont remplacés), ou un texte JSON
- `config` : fichier de configuration MCP (défaut mcp.json)
- `timeout` : secondes d'attente de la réponse (défaut 60)
- `save_as` : fichier où écrire le résultat complet (chemin relatif)
- `max_chars` : longueur maximale de la sortie (défaut 50000) ; save_as garde tout

### mcp_tools
Liste les outils d'un serveur MCP déclaré dans mcp.json (sans CSAgent) ; sortie : un outil par ligne.

- `server` *(obligatoire)* : nom du serveur dans le fichier de configuration (clé mcpServers)
- `config` : fichier de configuration MCP (défaut mcp.json)
- `timeout` : secondes d'attente par requête (défaut 60)

### parallel
Exécute plusieurs étapes indépendantes en même temps ; sortie : un résultat par branche.

- `branches` *(obligatoire)* : étapes à exécuter en même temps : {nom: {type: …, paramètres de ce type}} ; le résultat d'une branche se lit avec {{id.nom.output}}
- `max_workers` : nombre maximal de branches exécutées en même temps (entier ≥ 1 ; défaut : toutes, 4 au plus) ; jamais plus de 3 agents à la fois

Types interdits dans une branche : `human_approval`, `user_input`, `route`, `parallel`, `end`. Une branche `agent` a son propre CSAgent (0.9.24 ou plus récent), en lecture seule ; `csagent_url` et `csagent_key` y sont refusés. Un sous-workflow (`workflow`) est permis s'il ne contient aucune étape `human_approval`, `user_input`, `agent` ou `route`.

### python
Exécute un script Python (fichier ou code inline) avec l'interpréteur embarqué : aucun Python à installer.

- `script` : chemin d'un fichier .py (relatif au dossier de travail)
- `code` : code Python inline (alternative à script)
- `args` : arguments passés au script (liste YAML ou chaîne)
- `cwd` : dossier d'exécution (défaut : dossier de travail)
- `timeout` : secondes avant arrêt du processus (défaut 60)

### route
Demande à CSAgent de choisir l'étape suivante parmi des branches déclarées ; sortie : le choix.

- `question` *(obligatoire)* : question posée à CSAgent (accepte les {{variables}})
- `choices` *(obligatoire)* : branches possibles : {id d'étape: description}, la description aide CSAgent à choisir
- `default` : id de l'étape suivie si CSAgent ne répond pas par l'un des choix (défaut : le premier choix)
- `csagent_url` : URL de CSAgent (défaut : comme l'étape agent)
- `csagent_key` : clé d'API (défaut demo-secret)
- `timeout` : secondes sans donnée avant abandon (défaut 180)
- `auto_confirm` : true = approuver automatiquement les demandes de confirmation de CSAgent

Autres champs produits : `{{id.choix}}` (comme `output`) et `{{id.raison}}`, la raison donnée par CSAgent.

### shell
Exécute une commande shell (cmd.exe sous Windows, bash ailleurs).

- `cmd` *(obligatoire)* : commande exécutée par cmd.exe (Windows) ou bash ; sorties : output, stdout, stderr, returncode
- `timeout` : secondes avant arrêt du processus (défaut 60)
- `shell` : shell explicite : « bash », « sh » ou « pwsh » (défaut : le shell du système)

### transform
Évalue une expression Python pour transformer des données.

- `expression` *(obligatoire)* : expression Python évaluée ; les {{variables}} y sont insérées comme des données (échappées), jamais comme du code

### user_input
Demande un texte à l'humain (saisie, interface graphique ou terminal) ; sortie : le texte, aussi écrit dans un fichier.

- `prompt` *(obligatoire)* : question posée à l'humain
- `default` : texte pré-rempli, modifiable (défaut : vide)
- `required` : true = refuse un texte vide (défaut true)
- `save_as` : fichier (chemin relatif) où écrire le texte (défaut tmp/saisie/<id de l'étape>.txt)
- `voice` : true = bouton micro : dictée transcrite par CSAgent (interface graphique ; défaut false)
- `language` : langue parlée : fr, en… ou auto (défaut fr)
- `keep_audio` : true = garde l'enregistrement et sa transcription dans recordings/ et transcripts/ (défaut false : supprimés)
- `csagent_url` : URL de CSAgent pour la dictée (défaut http://localhost:8080)
- `csagent_key` : clé d'API de CSAgent (défaut demo-secret)

### workflow
Exécute un autre workflow comme une étape ; sortie : le message de son étape end.

- `path` *(obligatoire)* : fichier du sous-workflow, relatif au dossier du workflow parent (sans {{variable}})
- `inputs` : valeurs des entrées du sous-workflow : un dictionnaire {nom: valeur}, dont les noms sont déclarés dans son bloc « inputs »

Autre champ produit : `{{id.steps.<étape>.output}}`, le résultat d'une étape du sous-workflow.

## Variables {{…}}

- `{{today}}` : date du jour (AAAA-MM-JJ)
- `{{now}}` : date et heure (AAAA-MM-JJTHH:MM:SS)
- `{{run_id}}` : identifiant unique du run, format `nom_AAAA-MM-JJ_HH-MM-SS_xxxxxx` — stable pour toute l'exécution ; utilisez-le dans les `path` pour isoler les sorties de chaque run (ex. `output/{{run_id}}/fichier.csv`)
- `{{env.NOM}}` : variable d'environnement NOM
- `{{id.output}}` : résultat de l'étape « id » ; autres champs : {{id.returncode}}, {{id.stdout}}, {{id.status}}... selon le type
- `{{id.champ.cle.0}}` : chemin imbriqué dans un dictionnaire ou une liste (index à partir de 0) ; chemin absent = chaîne vide ; un dictionnaire ou une liste est rendu en JSON compact
- `{{state.nom}}` : variable d'état déclarée dans `state`
- `{{nom}}` : variable déclarée dans `inputs`

## Client MCP : appeler un serveur sans CSAgent (`mcp_tools`, `mcp_call`)

CSFlow parle lui-même MCP (bibliothèque standard, rien à installer). Les serveurs sont déclarés par leur **nom** dans `mcp.json` (le même format que `csagent --mcp-config`, clé `mcpServers`) :

```json
{"mcpServers": {
  "fichiers": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem", "."]},
  "api":      {"url": "https://exemple.org/mcp", "headers": {"Authorization": "Bearer ${MON_JETON}"}}
}}
```

- Deux transports : **stdio** (`command`, `args`, `env`, `cwd`) et **HTTP** « Streamable HTTP » (`url`, `headers`). Le transport SSE historique n'est pas géré.
- `${NOM}` est remplacé par la variable d'environnement (une variable absente est une erreur, jamais une valeur vide) : les secrets restent hors du fichier.
- Un workflow ne peut désigner qu'un serveur **déclaré** : il ne lance pas de commande et ne vise pas d'adresse de son choix.
- Un serveur reste ouvert pendant le workflow (une seule connexion pour toutes les étapes) et est fermé à sa fin.
- Le résultat d'un outil est une **donnée** : avec `save_as`, il s'écrit dans un fichier qu'un agent relit, sans être collé dans son instruction.
- Le fichier `mcp.json` sert aussi à CSAgent : il peut contenir les deux usages (par exemple le serveur `csflow` de CSAgent et vos serveurs d'outils).

## Mode MCP (`FlowPortal --mcp`)

Serveur MCP (stdio, JSON-RPC 2.0) qui expose les workflows du dossier `workflows/` à un client comme CSAgent.

| Outil | Paramètres | Réponse (JSON dans un bloc texte) |
|---|---|---|
| `csflow_list` | — | `cwd`, `workflows[]` : `file`, `name`, `description`, `steps`, `needs_human`, `uses_agent` |
| `csflow_check` | `workflow` | `ok`, `errors`, `warnings`, `issues[]` (`level`, `line`, `message`), `needs_human` |
| `csflow_run` | `workflow`, `wait_seconds` (≤ 55, défaut 50) | état du run, ou `started: false` + `reason` (`validation errors` + `issues`, run déjà en cours) ; erreur d'outil si `needs_human` |
| `csflow_status` | `run_id` (facultatif), `wait_seconds` | état du run |

État d'un run : `run_id`, `workflow`, `status` (`running` \| `done` \| `error`), `elapsed_s`, `progress`, `steps[]`
(`id`, `type`, `status`, `duration`, `returncode`, `output` tronquée, et `last_thought` tant qu'un agent y travaille), `current_step`, `agent_last_thought`, `next`,
`result`, `error`, `warnings` ; en échec : `failed_step` (`id`, `returncode`, `output` complète).

`workflow` = nom de fichier seul (`demo_report` ou `demo_report.yaml`) ; chemins, `..` et fichiers cachés refusés.
Un seul run à la fois ; un workflow avec `human_approval` ou `user_input` n'est jamais lancé par ce mode.