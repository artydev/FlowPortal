# Évolution de FlowPortal vers un moteur de graphe d'orchestration : avancement

Suivi de la mise en œuvre des propositions du document « FlowPortal : évolutions vers un moteur de graphe d'orchestration LLM ». Chaque étape a son dossier, chaque sous-étape son sous-dossier avec un README (objectif, travail, critères de fin) et ses tests intermédiaires.

**9 étapes · 51 sous-étapes · 119 tests automatiques.** Les tests sont écrits avant le code : ils échouent tant que la sous-étape n'est pas faite, puis servent de non-régression.

## Utilisation

1. Copier le dossier `evolution-graphe/` à la racine du dépôt FlowPortal (à côté de `engine.py`).
2. Voir où on en est :

   ```
   python evolution-graphe/lancer_tests.py
   ```

3. Travailler sous-étape par sous-étape, dans l'ordre : lire son `README.md`, rendre ses tests verts, lancer la suite existante, cocher la case ci-dessous et ajouter une ligne au journal. Une fois l'étape terminée, écrire son `RAPPORT.md` (ce qui a été fait, vérifications, points à relire).
4. Détail des échecs d'une étape ou d'une sous-étape :

   ```
   python evolution-graphe/lancer_tests.py -v 01-max-visits
   python evolution-graphe/lancer_tests.py -v 01-max-visits/02-limite
   ```

Le lanceur classe chaque sous-étape : **OK** (tests verts), **À FAIRE** (au moins un test échoue), **ERREUR** (un test plante : à regarder en premier), **MANUEL** (vérification à la main, voir son README).

Les tests du faux CSAgent écoutent sur 127.0.0.1 ; `_commun.py` ajoute `127.0.0.1` et `localhost` à `NO_PROXY` pour qu'ils ne passent jamais par le proxy d'entreprise.

## Ordre et dépendances

```mermaid
flowchart LR
  E00[00 Socle] --> E01[01 max_visits]
  E00 --> E02[02 Sortie structurée]
  E01 --> E03[03 Vue graphe]
  E00 --> E04[04 Sous-workflow]
  E00 --> E05[05 Variables d'état]
  E02 --> E06[06 Étape route]
  E03 --> E06
  E01 --> E07[07 Reprise]
  E05 --> E07
  E00 --> E08[08 Étape parallel]
```

| Phase | Étapes | But |
| --- | --- | --- |
| 0 | 00 | socle commun, sans changement visible |
| 1 · boucles fiables | 01, 02, 03 | rendre les boucles avec CSAgent sûres, fiables et visibles |
| 2 · composition | 04, 05, 06 | réutiliser des workflows, garder un état, router avec le LLM |
| 3 · robustesse | 07, 08 | reprise des longs lancements, parallélisme |

## Tableau de bord

| # | Étape | Réf. | Phase | Dépend de | Sous-étapes | Tests | Statut |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 00 | [Socle commun](00-socle/README.md) | prérequis | Phase 0 | — | 3/3 | 12 | fait |
| 01 | [Limite de passages par étape (max_visits)](01-max-visits/README.md) | P1 | Phase 1 | 00 | 5/5 | 15 | fait |
| 02 | [Sortie structurée de l'étape agent (output_schema)](02-sortie-structuree/README.md) | P2 | Phase 1 | 00 | 6/6 | 22 | fait |
| 03 | [Vue graphe dans le portail](03-vue-graphe/README.md) | P7 | Phase 1 | 01 | 5/5 | 12 | fait |
| 04 | [Étape workflow : un workflow comme sous-graphe](04-sous-workflow/README.md) | P3 | Phase 2 | 00 | 6/6 | 13 | fait |
| 05 | [Variables d'état (state: et set:)](05-variables-etat/README.md) | P6 | Phase 2 | 00 | 6/6 | 15 | fait |
| 06 | [Étape route : le LLM choisit parmi des branches déclarées](06-etape-route/README.md) | P8 | Phase 2 | 02, 03 | 5/5 | 10 | fait |
| 07 | [Sauvegarde et reprise d'un lancement](07-reprise/README.md) | P4 | Phase 3 | 00, 01, 05 | 8/8 | 10 | fait |
| 08 | [Étape parallel](08-etape-parallele/README.md) | P5 | Phase 3 | 00 | 7/7 | 10 | fait |

Statuts : à faire · en cours · fait · reporté.

## État de départ

Résultat de `lancer_tests.py` sur la branche principale le 2026-12-20, avant toute modification :

| Étape | Tests verts | Sous-étapes OK |
| --- | --- | --- |
| `00-socle` | 6/12 | 1/3 |
| `01-max-visits` | 2/15 | 0/5 |
| `02-sortie-structuree` | 1/22 | 0/6 |
| `03-vue-graphe` | 1/12 | 0/5 |
| `04-sous-workflow` | 0/13 | 0/6 |
| `05-variables-etat` | 0/15 | 0/6 |
| `06-etape-route` | 0/10 | 0/5 |
| `07-reprise` | 1/10 | 0/8 |
| `08-etape-parallele` | 0/10 | 0/7 |

Seuls les tests de non-régression (00.01) et quelques tests qui vérifient une absence (par exemple « sans `output_schema`, l'étape agent est inchangée ») passent déjà : c'est attendu.

Un prototype jetable de 00 et de 01.01 à 01.03 a servi à vérifier que ces tests sont atteignables : ils passent tous avec lui, et les 386 tests existants du dépôt aussi.

## Détail des étapes

### 00 · Socle commun (prérequis)

Préparer le moteur aux évolutions suivantes sans rien changer pour les workflows existants : figer le comportement actuel par des tests de non-régression, permettre aux gabarits `{{…}}` de lire des chemins imbriqués, et faire renvoyer un résultat à `WorkflowEngine.run()`. Ces deux changements servent P2, P3, P5 et P6.

- [x] [00.01 Tests de non-régression du moteur actuel](00-socle/01-non-regression/README.md) · 4 tests
- [x] [00.02 Gabarits sur des chemins imbriqués](00-socle/02-chemins-imbriques/README.md) · 5 tests
- [x] [00.03 run() renvoie un résultat](00-socle/03-resultat-run/README.md) · 3 tests

### 01 · Limite de passages par étape (max_visits) (P1)

Borner chaque boucle étape par étape. Aujourd'hui seul `MAX_STEP_RUNS = 500` limite tout le lancement : une boucle « corriger puis tester » avec CSAgent pourrait l'appeler environ 250 fois. On ajoute un compteur de passages exposé dans `ctx`, `max_visits` et une sortie `on_max_visits`.

- [x] [01.01 Compteur de passages dans ctx](01-max-visits/01-compteur/README.md) · 3 tests
- [x] [01.02 Arrêt au-delà de max_visits](01-max-visits/02-limite/README.md) · 2 tests
- [x] [01.03 Sortie de secours on_max_visits](01-max-visits/03-redirection/README.md) · 2 tests
- [x] [01.04 Validation par schema.py](01-max-visits/04-schema/README.md) · 5 tests
- [x] [01.05 Alerte : étape agent dans un cycle sans limite](01-max-visits/05-alerte-cycle-agent/README.md) · 3 tests

### 02 · Sortie structurée de l'étape agent (output_schema) (P2)

Faire renvoyer à l'étape `agent` un JSON vérifié, rangé dans `ctx[id]['data']`, pour router de façon fiable avec `next_if` (`{"var": "analyse.data.urgence"}`) et lire des champs dans les gabarits (`{{analyse.data.categorie}}`). Le code de validation va dans un module autonome `sortie_structuree.py`, réutilisé par l'étape `route` (étape 06).

- [x] [02.01 Validation d'un JSON contre un schéma](02-sortie-structuree/01-validation/README.md) · 6 tests
- [x] [02.02 Extraction du JSON d'une réponse](02-sortie-structuree/02-extraction/README.md) · 5 tests
- [x] [02.03 Consigne ajoutée au prompt](02-sortie-structuree/03-consigne/README.md) · 2 tests
- [x] [02.04 Intégration dans l'étape agent](02-sortie-structuree/04-integration-agent/README.md) · 4 tests
- [x] [02.05 Relance si la réponse n'est pas conforme](02-sortie-structuree/05-relance/README.md) · 2 tests
- [x] [02.06 Validation par schema.py](02-sortie-structuree/06-schema/README.md) · 3 tests

### 03 · Vue graphe dans le portail (P7)

Rendre le graphe visible : un onglet **Graphe** dans le panneau d'un workflow, généré à partir du YAML, avec les cycles mis en évidence, l'étape en cours surlignée pendant un lancement et le chemin parcouru dans l'historique. La logique (`Portal.graph`) reste testable sans navigateur, comme le reste de `portal.py`.

- [x] [03.01 Portal.graph(nom) : nœuds et arêtes](03-vue-graphe/01-api-graphe/README.md) · 5 tests
- [x] [03.02 Cycles et limites](03-vue-graphe/02-cycles/README.md) · 3 tests
- [x] [03.03 next_if transmis au démarrage](03-vue-graphe/03-evenement-demarrage/README.md) · 1 tests
- [x] [03.04 Chemin parcouru enregistré dans l'historique](03-vue-graphe/04-chemin-parcouru/README.md) · 1 tests
- [x] [03.05 Onglet Graphe dans ui/portal.html](03-vue-graphe/05-rendu-ui/README.md) · 2 tests + manuel

### 04 · Étape workflow : un workflow comme sous-graphe (P3)

Appeler un autre workflow comme une étape, avec ses propres entrées, pour ne plus recopier les parties communes (lecture de mails, inventaire, rapport). Le sous-workflow partage les rappels du parent (événements, validations, saisies, arrêt, bac à sable) ; sa sortie est le message de son étape `end` et son `ctx` est lisible par `{{appel.steps.<id>.output}}`.

- [x] [04.01 Nœud workflow : appel et sortie](04-sous-workflow/01-noeud-workflow/README.md) · 2 tests
- [x] [04.02 Événements de l'enfant transmis au parent](04-sous-workflow/02-evenements/README.md) · 2 tests
- [x] [04.03 Erreur dans l'enfant](04-sous-workflow/03-erreurs-enfant/README.md) · 2 tests
- [x] [04.04 Garde-fous : appels circulaires, profondeur, fichier absent](04-sous-workflow/04-garde-fous/README.md) · 3 tests
- [x] [04.05 Arrêt propagé à l'enfant](04-sous-workflow/05-annulation/README.md) · 1 tests
- [x] [04.06 Validation par schema.py](04-sous-workflow/06-schema/README.md) · 3 tests

### 05 · Variables d'état (state: et set:) (P6)

Donner au workflow un état déclaré qui survit aux passages d'une boucle : des variables typées en tête du fichier, chacune avec sa règle de fusion (`replace`, `append`, `merge`, `add`), mises à jour par `set:` sur n'importe quelle étape. C'est l'équivalent déclaratif des réducteurs de LangGraph. Les variables se lisent avec `{{state.nom}}` et `{"var": "state.nom"}`.

- [x] [05.01 Déclaration et valeurs initiales](05-variables-etat/01-declaration/README.md) · 1 tests
- [x] [05.02 set: avec la règle replace](05-variables-etat/02-set-replace/README.md) · 3 tests
- [x] [05.03 Règles append, add et merge](05-variables-etat/03-reducteurs/README.md) · 3 tests
- [x] [05.04 Valeurs calculées par JsonLogic](05-variables-etat/04-valeurs-jsonlogic/README.md) · 1 tests
- [x] [05.05 Lecture dans les gabarits et le routage](05-variables-etat/05-lecture/README.md) · 2 tests
- [x] [05.06 Validation par schema.py](05-variables-etat/06-schema/README.md) · 5 tests

### 06 · Étape route : le LLM choisit parmi des branches déclarées (P8)

Un routeur piloté par le LLM, sans texte libre : l'étape `route` pose une question à CSAgent, qui ne peut répondre que par l'un des `choices` déclarés. Toute réponse hors liste mène à `default`. C'est le motif « routeur » des graphes d'orchestration, en gardant la règle : le LLM ne crée jamais d'arête.

- [x] [06.01 Le choix du LLM détermine l'étape suivante](06-etape-route/01-choix/README.md) · 2 tests
- [x] [06.02 Réponse hors liste : branche par défaut](06-etape-route/02-hors-liste/README.md) · 2 tests
- [x] [06.03 Question envoyée au LLM](06-etape-route/03-consigne/README.md) · 1 tests
- [x] [06.04 Validation par schema.py](06-etape-route/04-schema/README.md) · 4 tests
- [x] [06.05 Arêtes route dans la vue graphe](06-etape-route/05-graphe/README.md) · 1 tests

### 07 · Sauvegarde et reprise d'un lancement (P4)

Ne plus tout relancer après un plantage, une fermeture du portail ou une validation humaine qui attend jusqu'au lendemain. Après chaque étape, le moteur écrit l'état du lancement (`state.json`) ; un lancement « Arrêté » ou en erreur peut repartir de l'étape suivante, à condition que le YAML n'ait pas changé.

- [x] [07.01 Écriture de state.json](07-reprise/01-ecriture/README.md) · 3 tests
- [x] [07.02 Mise à jour après chaque étape](07-reprise/02-apres-chaque-etape/README.md) · 1 tests
- [x] [07.03 Reprise depuis l'étape suivante](07-reprise/03-reprise/README.md) · 1 tests
- [x] [07.04 Refus si le YAML a changé](07-reprise/04-yaml-modifie/README.md) · 1 tests
- [x] [07.05 Masquage des secrets](07-reprise/05-secrets/README.md) · 1 tests
- [x] [07.06 Étapes non rejouables](07-reprise/06-non-rejouables/README.md) · 2 tests
- [x] [07.07 Bouton Reprendre dans le portail](07-reprise/07-portail/README.md) · manuel
- [x] [07.08 Purge des anciennes sauvegardes](07-reprise/08-purge/README.md) · 1 tests

### 08 · Étape parallel (P5)

Exécuter en même temps des appels indépendants (plusieurs requêtes HTTP ou MCP, plusieurs commandes) au lieu de les enchaîner. Chaque branche est une étape d'un seul nœud ; leurs résultats sont rangés sous l'id de l'étape `parallel` (`{{collecte.meteo.output}}`).

- [x] [08.01 Exécution des branches et résultats](08-etape-parallele/01-execution/README.md) · 1 tests
- [x] [08.02 Exécution réellement simultanée](08-etape-parallele/02-simultaneite/README.md) · 1 tests
- [x] [08.03 Échec d'une branche](08-etape-parallele/03-erreurs/README.md) · 2 tests
- [x] [08.04 Types interdits dans une branche](08-etape-parallele/04-interdits/README.md) · 3 tests
- [x] [08.05 Arrêt pendant les branches](08-etape-parallele/05-annulation/README.md) · 1 tests
- [x] [08.06 Événements par branche](08-etape-parallele/06-evenements/README.md) · 1 tests
- [x] [08.07 Limite de simultanéité (max_workers)](08-etape-parallele/07-max-workers/README.md) · 1 tests

## Définition commune de « fini »

Une sous-étape est faite quand :

- ses tests intermédiaires passent ;
- la suite existante passe toujours (`py -m unittest discover -s tests -p "test_*.py"`) ;
- les tests de non-régression `00-socle/01-non-regression` passent toujours ;
- `python engine.py --check` ne signale rien de nouveau sur les workflows de `workflows/` ;
- la documentation est à jour quand un mot-clé YAML change (`REFERENCE.md` et `csflow.schema.json` régénérés).

Une étape est faite quand toutes ses sous-étapes le sont et que sa propre « définition de fini » (dans son README) est cochée.

## Décisions à prendre

| # | Question | Étape | Décision | Date |
| --- | --- | --- | --- | --- |
| D1 | Principe « le LLM ne choisit que parmi des branches déclarées » adopté comme règle de conception ? | toutes | | |
| D2 | Étape agent dans un cycle sans `max_visits` : avertissement ou erreur de `--check` ? | 01.05 | avertissement (retenu par défaut, à confirmer par l'équipe) | 2026-12-22 |
| D3 | Validation JSON maison ou dépendance `jsonschema` (compilation Nuitka) ? | 02.01 | validation maison (retenu par défaut, à confirmer par l'équipe) | 2026-12-22 |
| D4 | Nombre de relances d'une sortie structurée invalide (proposition : 1) | 02.05 | 1, constante `MAX_RELANCES` (retenu par défaut, à confirmer par l'équipe) | 2026-12-22 |
| D5 | Rendu de la vue graphe : SVG écrit à la main ou bibliothèque embarquée hors ligne ? | 03.05 | SVG écrit à la main, disposition isolée dans `ui/graph-layout.js` pour pouvoir passer à dagre (validé par Artydev) | 2026-12-22 |
| D6 | Profondeur maximale des sous-workflows (proposition : 3) | 04.04 | 3 niveaux sous le workflow principal, constante `MAX_PROFONDEUR` (retenu par défaut, à confirmer par l'équipe) | 2026-12-22 |
| D7 | Types d'étapes non rejouables lors d'une reprise | 07.06 | `shell`, `python`, `http_post`, `file_write`, `mcp_call`, `agent`, et tout sous-workflow qui en contient une ; constante `NON_REJOUABLES` (retenu par défaut, à confirmer par l'équipe) | 2026-12-23 |
| D8 | Nombre de sauvegardes gardées (proposition : 50) | 07.08 | 50, constante `GARDER` (retenu par défaut, à confirmer par l'équipe) | 2026-12-23 |
| D9 | L'étape `parallel` est-elle utile pour nos workflows actuels, ou reportée ? | 08 | utile : faite, et `weather-2.yaml` interroge ses villes en parallèle (décidé par Artydev) | 2026-12-23 |

## Journal d'avancement

| Date | Étape | Ce qui a été fait | Qui |
| --- | --- | --- | --- |
| 2026-12-20 | — | Création du dossier de suivi, des README et des tests intermédiaires | |
| 2026-12-21 | 00.01 | Les 4 tests de non-régression sont copiés dans `tests/test_engine.py` (classe `NonRegressionRoutageTests`) : ils tournent avec la suite existante (390 tests verts) et restent dans `evolution-graphe/`. Aucun changement du moteur. | Claude |
| 2026-12-21 | 00.02 | `engine._raw_value()` parcourt le chemin après l'id d'étape (dictionnaires puis index de listes, via `jsonlogic._var()`) ; `resolve()` rend un dict ou une liste en JSON compact. Un champ direct dont le nom contient un point reste prioritaire. 6 tests ajoutés à `tests/test_engine.py` (396 verts), doc mise à jour (README, REFERENCE, CSFLOW_LLM_GUIDE). | Claude |
| 2026-12-21 | 00.03 | `WorkflowEngine.run()` renvoie `{status, message, step_id, ctx}` à chaque sortie de `_run()` (fin, `end`, erreur d'étape, contrôle du fichier, `MAX_STEP_RUNS`, étape inconnue, arrêt). Événements inchangés ; `app.py`, `portal.py`, `mcp_server.py` et la ligne de commande ignorent la valeur. 7 tests ajoutés à `tests/test_engine.py` (403 verts). | Claude |
| 2026-12-21 | 00 | Étape terminée : 12/12 dans `lancer_tests.py 00-socle`, 403/403 dans la suite existante, `engine.py --check` sans erreur sur les 35 workflows, aucune régression dans les étapes 01 à 08. Rapport : [00-socle/RAPPORT.md](00-socle/RAPPORT.md). | Claude |
| 2026-12-22 | 01.01 | Compteur `WorkflowEngine.visits`, rangé dans `ctx[id]['visits']` (étape sautée comprise). 2 tests ajoutés à `tests/test_engine.py`. | Claude |
| 2026-12-22 | 01.02 | Contrôle de `max_visits` avant l'exécution : `workflow_error` et `status: error`, sans exécuter l'étape. 2 tests ajoutés. | Claude |
| 2026-12-22 | 01.03 | `on_max_visits` : événement `step_skip` (`cause: max_visits`) puis saut vers la cible ; libellé adapté dans `ui/index.html`. 2 tests ajoutés. | Claude |
| 2026-12-22 | 01.04 | `COMMON_KEYS` et contrôles de `schema.check()`, messages dans `friendly.py`, `csflow.schema.json` régénéré, README, REFERENCE et CSFLOW_LLM_GUIDE à jour. 5 tests ajoutés à `tests/test_schema.py`. | Claude |
| 2026-12-22 | 01.05 | `schema.aretes()`, `cycles()` et `cycles_sans_limite()` ; avertissement pour une étape `agent` dans une boucle que rien ne limite (D2 : avertissement par défaut). 5 tests ajoutés. | Claude |
| 2026-12-22 | 01 | Étape terminée : 15/15 dans `lancer_tests.py 01-max-visits`, 421/421 dans la suite existante, `engine.py --check` sans erreur sur les 35 workflows. `demo_autofix.yaml` réécrit en boucle bornée (2 tests). Rapport : [01-max-visits/RAPPORT.md](01-max-visits/RAPPORT.md). | Claude |
| 2026-12-22 | 02.01 | `sortie_structuree.valider()` : type, required, properties, enum, minimum, maximum, items, sans dépendance externe (D3). 7 tests dans le nouveau fichier `tests/test_sortie_structuree.py`. | Claude |
| 2026-12-22 | 02.02 | `sortie_structuree.extraire_json()` : texte entier, dernier bloc ```json, dernier objet `{…}` ; une réponse coupée donne `None`. 8 tests ajoutés. | Claude |
| 2026-12-22 | 02.03 | `sortie_structuree.consigne()` : prompt, demande de JSON, schéma, puis erreurs en relance. 2 tests ajoutés. | Claude |
| 2026-12-22 | 02.04 | `output_schema` sur l'étape `agent` : consigne envoyée, réponse vérifiée, objet rangé dans `ctx[id]["data"]`. L'échange avec CSAgent est isolé dans `_echange()`, sans changement. 2 tests ajoutés. | Claude |
| 2026-12-22 | 02.05 | Une relance avec les erreurs (`MAX_RELANCES = 1` dans `nodes/agent_node.py`, D4), puis `status: error`. Une erreur de CSAgent ou un arrêt ne déclenche pas de relance. 5 tests ajoutés. | Claude |
| 2026-12-22 | 02.06 | `sortie_structuree.verifier_schema()` appelé par `schema.check()`, message dans `friendly.py`, `csflow.schema.json` régénéré, README, REFERENCE et CSFLOW_LLM_GUIDE à jour. `workflows/demo_classement.yaml` ajouté. 6 tests ajoutés. | Claude |
| 2026-12-22 | 02 | Étape terminée : 22/22 dans `lancer_tests.py 02-sortie-structuree`, 451/451 dans la suite existante, `engine.py --check` sans erreur sur les 36 workflows. Démo réussie avec le vrai CSAgent (`deepseek-v4-flash`). Rapport : [02-sortie-structuree/RAPPORT.md](02-sortie-structuree/RAPPORT.md). | Claude |
| 2026-12-22 | 03.01 | `Portal.graph(nom)` renvoie les nœuds et les arêtes d'un workflow ; `schema.aretes()` porte maintenant un libellé, écrit par `jsonlogic.resume()` pour les règles. 9 tests ajoutés (460 verts). | Claude |
| 2026-12-22 | 03.02 | `Portal.graph()` liste les boucles (`cycles`) et porte `max_visits` sur chaque nœud. 2 tests ajoutés (462 verts). | Claude |
| 2026-12-22 | 03.03 | `workflow_start` transmet `next_if`. L'interface classique, qui lit ses étapes par `load_workflow`, le reçoit aussi et dessine les branches. 2 tests ajoutés (464 verts). | Claude |
| 2026-12-22 | 03.04 | Chaque lancement enregistré porte `path`, les ids des étapes dans l'ordre de démarrage, limité à 500. 2 tests ajoutés (466 verts). | Claude |
| 2026-12-22 | 03.05 | Onglet **Graphe** dans le panneau (suivi en direct) et dans le résultat d'un lancement (chemin parcouru), en SVG écrit à la main (D5). Disposition isolée dans `ui/graph-layout.js`. 3 tests Python (469 verts) et 11 tests JavaScript ajoutés (35 verts). | Claude |
| 2026-12-22 | 03 | Étape terminée : 12/12 dans `lancer_tests.py 03-vue-graphe`, 469/469 dans la suite existante, 35/35 en JavaScript, `engine.py --check` sans erreur. Rendu vérifié dans Chromium. Rapport : [03-vue-graphe/RAPPORT.md](03-vue-graphe/RAPPORT.md). | Claude |
| 2026-12-22 | 04.01 | Étape `workflow` (`nodes/workflow_node.py`) : `output` = message de `end`, `steps` = `ctx` de l'enfant. `WorkflowEngine.sous_moteur()` construit le moteur de l'enfant avec les rappels du parent. 6 tests dans le nouveau fichier `tests/test_sous_workflow.py` (475 verts). | Claude |
| 2026-12-22 | 04.02 | `WorkflowEngine._relais()` : ids préfixés (`appel/salut`), champ `parent`, événements `subworkflow_*`. Étapes de l'enfant affichées sous l'étape appelante (portail, chat, résultat, `children` dans l'historique). 12 tests Python (487 verts) et 2 tests JavaScript (37 verts) ajoutés. | Claude |
| 2026-12-22 | 04.03 | L'étape `workflow` est en erreur avec le message de l'enfant ; `continue_on_error` et `next_if` sur `appel.status` s'appliquent. 4 tests ajoutés (491 verts). | Claude |
| 2026-12-22 | 04.04 | `refus()` dans `nodes/workflow_node.py` : appel circulaire, plus de 3 niveaux (D6), fichier absent ; YAML illisible signalé sans exception. Un brouillon reste sous bac à sable quand un autre workflow l'appelle. 5 tests ajoutés (496 verts). | Claude |
| 2026-12-22 | 04.05 | L'enfant reçoit le même `threading.Event` : arrêt avant son étape suivante, script en cours interrompu, étapes marquées arrêtées dans l'historique. 2 tests ajoutés (498 verts). | Claude |
| 2026-12-22 | 04.06 | `schema.check()` contrôle `path` et `inputs` ; `schema.check_file()`, utilisé par `--check` et le serveur MCP, ouvre les sous-workflows. Cartes du portail et refus des étapes humaines par MCP étendus aux sous-workflows. `weather-2.yaml` découpé avec `weather-ville.yaml`. Documentation et `csflow.schema.json` à jour. 9 tests ajoutés (507 verts). | Claude |
| 2026-12-22 | 04 | Étape terminée : 13/13 dans `lancer_tests.py 04-sous-workflow`, 507/507 dans la suite existante, 37/37 en JavaScript, `engine.py --check` sans erreur sur les 37 workflows. Rendu vérifié dans Chromium. Rapport : [04-sous-workflow/RAPPORT.md](04-sous-workflow/RAPPORT.md). | Claude |
| 2026-12-22 | 05.01 | Nouveau module `etat.py` : types et valeurs de départ. `ctx['state']` est créé au démarrage quand le workflow a un bloc `state:` ; une étape d'id `state` est alors refusée. 4 tests dans le nouveau fichier `tests/test_etat.py`. | Claude |
| 2026-12-22 | 05.02 | `set:` appliqué après l'étape (`WorkflowEngine._apply_set`), valeurs converties dans le type déclaré (`etat.convertir`). Valeur impossible : étape en erreur, ou avertissement avec `continue_on_error`. 9 tests ajoutés. | Claude |
| 2026-12-22 | 05.03 | Règles `append`, `add` et `merge` dans `etat.fusionner()` ; `replace` quand `reduce` est absent. 4 tests ajoutés. | Claude |
| 2026-12-22 | 05.04 | `jsonlogic.est_regle()` distingue une règle d'un dictionnaire de données ; la règle est évaluée sur `ctx`, état compris. 6 tests ajoutés. | Claude |
| 2026-12-22 | 05.05 | Rien à changer dans le moteur (00.02 suffisait) : gabarits, `skip_if`, `transform`, `skip_if_logic` et `next_if` lisent l'état. Section du README avec l'exemple `historique_erreurs.yaml`, exécuté avec un faux agent. 3 tests ajoutés. | Claude |
| 2026-12-22 | 05.06 | `schema.check()` contrôle le bloc `state:`, les `set:` (variable non déclarée, valeur fixe impossible à convertir) et la lecture de variables non déclarées. Messages dans `friendly.py`, `csflow.schema.json` régénéré, README, REFERENCE et CSFLOW_LLM_GUIDE à jour. 11 tests ajoutés. | Claude |
| 2026-12-22 | 05 | Étape terminée : 15/15 dans `lancer_tests.py 05-variables-etat`, 544/544 dans la suite existante, 37/37 en JavaScript, `engine.py --check` sans erreur sur les 37 workflows. Rapport : [05-variables-etat/RAPPORT.md](05-variables-etat/RAPPORT.md). | Claude |
| 2026-12-22 | 06.01 | Étape `route` (`nodes/route_node.py`) : le moteur suit `choix`, la raison est dans `{{id.raison}}` et dans l'événement `step_done`. L'échange JSON avec CSAgent (consigne, contrôle, relance) devient `agent_node.demander_json()`, partagé avec l'étape `agent`. 8 tests dans le nouveau fichier `tests/test_route.py`. | Claude |
| 2026-12-22 | 06.02 | Réponse hors liste, même après la relance : branche par défaut, `status: ok` et un `workflow_warning` qui cite l'étape, la branche suivie et la réponse reçue. 7 tests ajoutés. | Claude |
| 2026-12-22 | 06.03 | Question, choix avec leur description, puis demande de JSON ; CSAgent est prié de seulement choisir, sans traiter la demande. 3 tests ajoutés. | Claude |
| 2026-12-22 | 06.04 | `schema.check()` contrôle `question`, `choices` et `default` (`_verifier_route`), messages dans `friendly.py`, `csflow.schema.json`, README, REFERENCE et CSFLOW_LLM_GUIDE à jour. `workflows/tri_demandes.yaml` ajouté ; l'exemple du dossier avait une étape `user_input` sans `prompt`, corrigé. 6 tests ajoutés. | Claude |
| 2026-12-22 | 06.05 | `schema.aretes()` : une arête `route` par choix, libellée par sa description ; forme « décision ». Raison de chaque choix gardée dans l'historique (`routes`) et affichée au survol de la flèche et dans le détail de l'étape. Une `route` dans une boucle sans limite est signalée comme un `agent`. 4 tests Python et 1 test JavaScript ajoutés, rendu vérifié dans Chromium. | Claude |
| 2026-12-22 | 06 | Étape terminée : 10/10 dans `lancer_tests.py 06-etape-route`, 572/572 dans la suite existante, 38/38 en JavaScript, `engine.py --check` sans erreur sur les 38 workflows. Non essayé avec le vrai CSAgent. Rapport : [06-etape-route/RAPPORT.md](06-etape-route/RAPPORT.md). | Claude |
| 2026-12-23 | 07.01 | Nouveau module `sauvegarde.py` (écriture atomique, lecture) et paramètre `checkpoint_dir` de `WorkflowEngine` : `state.json` est écrit après chaque étape. `run_id` a un suffixe aléatoire. 7 tests dans le nouveau fichier `tests/test_reprise.py`. | Claude |
| 2026-12-23 | 07.02 | Point de reprise écrit au démarrage de chaque étape (`en_cours`) puis avant `step_done`. Une étape en erreur ou interrompue reste à faire. 9 tests ajoutés. | Claude |
| 2026-12-23 | 07.03 | `resume_from` : le moteur recharge l'état et repart de l'étape suivante, avec le même `run_id` (`workflow_start` porte `resumed: true`). Un verrou du système empêche deux exécutions du même lancement. 11 tests ajoutés, dont un programme tué en pleine étape. | Claude |
| 2026-12-23 | 07.04 | Reprise refusée si le YAML a changé, avant tout autre contrôle du fichier. 3 tests ajoutés. | Claude |
| 2026-12-23 | 07.05 | Nouveau module `masquage.py`, commun à l'historique et aux sauvegardes : les valeurs secrètes de `ctx` deviennent `***`. Une entrée secrète saisie n'est pas écrite, et la reprise est alors refusée. 8 tests ajoutés. | Claude |
| 2026-12-23 | 07.06 | Une étape à effet de bord interrompue ou en échec (`shell`, `python`, `http_post`, `file_write`, `mcp_call`, `agent`, ou sous-workflow qui en contient une) n'est rejouée qu'avec `resume_force` (D7, liste par défaut). 5 tests ajoutés. | Claude |
| 2026-12-23 | 07.07 | Bouton **Reprendre** dans le résultat d'un lancement et dans son bilan, avec confirmation pour une étape à effet de bord. Un lancement coupé par la fermeture du portail est ajouté à l'historique à la réouverture. Une validation sans réponse n'est plus un refus. 13 tests Python et 2 tests JavaScript ajoutés, parcours vérifié dans Chromium. | Claude |
| 2026-12-23 | 07.08 | `sauvegarde.purger()`, appelée au démarrage du portail : les 50 sauvegardes les plus récentes sont gardées (D8). 3 tests ajoutés. | Claude |
| 2026-12-23 | 07 | Étape terminée : 10/10 dans `lancer_tests.py 07-reprise`, 631/631 dans la suite existante, 40/40 en JavaScript, `engine.py --check` sans erreur sur les 38 workflows. Parcours vérifié dans Chromium, portail tué puis rouvert. Non essayé sous Windows. Rapport : [07-reprise/RAPPORT.md](07-reprise/RAPPORT.md). | Claude |
| 2026-12-23 | 07 | Correctif Windows : `state.json` occupé par un autre programme (« Accès refusé », 1 erreur sur 631 dans la suite lancée sous Windows). Écriture, effacement et lecture réessaient un court moment. 4 tests ajoutés, dont un propre à Windows. | Claude |
| 2026-12-23 | 08.01 à 08.07 | Étape `parallel` (`nodes/parallel_node.py`) : branches exécutées dans des fils à part, événements émis par le seul fil du moteur. Contrôle par `--check`, arrêt, reprise, affichage côte à côte dans le portail, documentation et `csflow.schema.json`. 26 tests Python dans le nouveau fichier `tests/test_parallele.py` et 1 test JavaScript. | Claude |
| 2026-12-23 | 08 | `weather-2.yaml` interroge ses dix villes en parallèle, 5 à la fois, avec les mêmes fichiers produits que `weather.yaml`. | Claude |
| 2026-12-23 | 08 | Étape terminée : 10/10 dans `lancer_tests.py 08-etape-parallele`, 661 tests dans la suite existante, 41/41 en JavaScript, `engine.py --check` sans erreur sur les 38 workflows. Non essayé sous Windows. Rapport : [08-etape-parallele/RAPPORT.md](08-etape-parallele/RAPPORT.md). | Claude |
| 2026-12-23 | 08 | Complément demandé par Artydev : une branche peut appeler un sous-workflow sans étape humaine ni CSAgent. `weather-2.yaml` appelle `weather-ville.yaml` en parallèle. Nouveau module `console.py` pour l'affichage dans le terminal. 10 tests ajoutés (671). | Claude |

## Contenu du dossier

```
evolution-graphe/
├── AVANCEMENT.md          ce fichier
├── lancer_tests.py        lanceur et bilan par sous-étape
├── _commun.py             outils de test (lancer un workflow, faux CSAgent, schema.check)
├── 00-socle/
│   ├── README.md
│   ├── 01-non-regression/
│   ├── 02-chemins-imbriques/
│   └── 03-resultat-run/
├── 01-max-visits/
│   ├── README.md
│   ├── 01-compteur/
│   ├── 02-limite/
│   ├── 03-redirection/
│   ├── 04-schema/
│   └── 05-alerte-cycle-agent/
├── 02-sortie-structuree/
│   ├── README.md
│   ├── 01-validation/
│   ├── 02-extraction/
│   ├── 03-consigne/
│   ├── 04-integration-agent/
│   ├── 05-relance/
│   └── 06-schema/
├── 03-vue-graphe/
│   ├── README.md
│   ├── 01-api-graphe/
│   ├── 02-cycles/
│   ├── 03-evenement-demarrage/
│   ├── 04-chemin-parcouru/
│   └── 05-rendu-ui/
├── 04-sous-workflow/
│   ├── README.md
│   ├── 01-noeud-workflow/
│   ├── 02-evenements/
│   ├── 03-erreurs-enfant/
│   ├── 04-garde-fous/
│   ├── 05-annulation/
│   └── 06-schema/
├── 05-variables-etat/
│   ├── README.md
│   ├── 01-declaration/
│   ├── 02-set-replace/
│   ├── 03-reducteurs/
│   ├── 04-valeurs-jsonlogic/
│   ├── 05-lecture/
│   └── 06-schema/
├── 06-etape-route/
│   ├── README.md
│   ├── 01-choix/
│   ├── 02-hors-liste/
│   ├── 03-consigne/
│   ├── 04-schema/
│   └── 05-graphe/
├── 07-reprise/
│   ├── README.md
│   ├── 01-ecriture/
│   ├── 02-apres-chaque-etape/
│   ├── 03-reprise/
│   ├── 04-yaml-modifie/
│   ├── 05-secrets/
│   ├── 06-non-rejouables/
│   ├── 07-portail/
│   └── 08-purge/
└── 08-etape-parallele/
    ├── README.md
    ├── 01-execution/
    ├── 02-simultaneite/
    ├── 03-erreurs/
    ├── 04-interdits/
    ├── 05-annulation/
    ├── 06-evenements/
    └── 07-max-workers/
```

Chaque sous-dossier contient un `README.md` et, sauf vérification manuelle, un fichier `test_<étape>_<sous-étape>_<nom>.py`. Certaines étapes ont aussi un dossier `exemples/` avec un workflow YAML qui utilise la nouveauté.
