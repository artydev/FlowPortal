# Rapport · Étape 07 · Sauvegarde et reprise d'un lancement

Date : 2026-12-23 · Statut : **fait** · Branche : `claude/project-thread-e60wcm` (vers `evolution-graphe`)

## En bref

Un lancement arrêté, en erreur ou coupé par la fermeture du portail peut repartir de l'étape où il s'est arrêté, sans
refaire les précédentes. Dans l'historique, il porte la mention « à reprendre » ; son résultat a un bouton **Reprendre**.

Le moteur tient à jour `sauvegardes/<run_id>/state.json` au début et à la fin de chaque étape. Il n'y a rien à ajouter
dans les fichiers YAML.

| Sous-étape | Résultat | Tests |
| --- | --- | --- |
| 07.01 Écriture | `state.json` écrit d'un seul coup, `run_id` unique | 3/3 |
| 07.02 Après chaque étape | état avancé avant que l'interface apprenne la fin de l'étape | 1/1 |
| 07.03 Reprise | mêmes résultats, mêmes compteurs, même `run_id` | 1/1 |
| 07.04 YAML modifié | reprise refusée, avec l'explication | 1/1 |
| 07.05 Secrets | valeurs secrètes remplacées par `***` | 1/1 |
| 07.06 Non rejouables | confirmation demandée avant de refaire une étape à effet de bord | 2/2 |
| 07.07 Portail | bouton **Reprendre**, lancements interrompus retrouvés | manuel, fait |
| 07.08 Purge | 50 sauvegardes gardées | 1/1 |

Le code est dans `sauvegarde.py` (état, verrou, règles de reprise) et `masquage.py` (secrets, partagé avec l'historique).

## Comportements à connaître

- **Étape en échec ou interrompue** : elle est refaite depuis son début. Pour `shell`, `python`, `http_post`,
  `file_write`, `mcp_call`, `agent`, ou un sous-workflow qui en contient une, le portail demande d'abord confirmation.
- **Sous-workflow interrompu** : il est rejoué en entier, il n'a pas de sauvegarde à lui.
- **YAML modifié** : reprise refusée. Seul le workflow lancé est vérifié, pas ses sous-workflows.
- **Secrets** : `{{env.NOM}}` est relu à la reprise. En revanche, le résultat d'une étape déjà faite qui contenait la
  clé vaut `***` ; un avertissement nomme ces étapes. Une entrée secrète (`api_key`…) saisie au lancement empêche la
  reprise.
- **`max_visits` atteint** : pas de reprise, elle s'arrêterait au même endroit.
- **Disque plein** : le lancement continue, avec un avertissement, mais ne pourra pas être repris.

## Changements qui dépassent la reprise

1. **Validation sans réponse** : au bout de 10 minutes, le moteur suivait `on_reject`, comme si quelqu'un avait refusé.
   Le lancement s'arrête maintenant sur l'étape et attend d'être repris. Sans cela, reprendre une validation le lendemain
   était impossible. La même règle vaut pour `user_input`.
2. **`run_id`** a 6 caractères de plus : `nom_AAAA-MM-JJ_HH-MM-SS_xxxxxx`. Les dossiers `output/{{run_id}}/` aussi.
3. **Portail fermé pendant un lancement** : il n'en restait aucune trace. Il apparaît maintenant comme « Interrompu ».
4. **`PWD`** (dossier courant sous Linux) n'est plus masqué comme un mot de passe dans l'historique.

## Vérifications

| Contrôle | Avant | Après |
| --- | --- | --- |
| `python evolution-graphe/lancer_tests.py 07-reprise` | 1/10 | **10/10** |
| Suite du dépôt (`tests/test_*.py`) | 572/572 | **631/631** (59 tests ajoutés) |
| Tests JavaScript (`node --test tests/js/*.test.js`) | 38/38 | **40/40** |
| `python engine.py --check` sur les workflows | aucune erreur (38) | aucune erreur (38) |
| Étapes 00 à 06 de `lancer_tests.py` | toutes OK | toutes OK |

Parcours fait dans Chromium, sous Linux : portail **tué** pendant une validation, rouvert, lancement repris, étape
`shell` en échec refaite après confirmation, puis refus après modification du YAML. Aucune erreur JavaScript.

## À relire

1. **Liste des étapes à confirmer (D7)** et **50 sauvegardes gardées (D8)** : valeurs par défaut, à valider en équipe.
2. **Échec traité comme une interruption** : la feuille de route ne parlait que des étapes interrompues. Une commande qui
   échoue a pu agir en partie, donc la confirmation est demandée aussi dans ce cas.
3. **Données en clair** : hors secrets reconnus par leur nom, `state.json` contient les sorties complètes des étapes. Il
   reste sur le poste, et `sauvegardes/` est dans le `.gitignore`.
4. **Pas de bouton dans le chat ni dans l'interface classique** : leurs lancements se reprennent depuis le portail. La
   ligne de commande et le serveur MCP n'écrivent pas de sauvegarde.
5. **Non essayés** : le bouton **Reprendre** sous Windows, le vrai CSAgent et l'exécutable compilé.

Pour l'essai sous Windows : relancer la suite de tests, puis fermer le portail pendant une validation, le rouvrir et
cliquer sur **Reprendre**.

## Correctif après l'essai sous Windows (2026-12-23)

La suite lancée sous Windows a donné 1 erreur sur 631 : « Accès refusé » en remplaçant `state.json`. Windows refuse de
remplacer un fichier ouvert ailleurs. Dans ce test, FlowPortal n'avait plus aucun fichier ouvert : la cause probable est
un autre programme, comme l'antivirus. En usage réel, le portail qui lit l'état pendant que le moteur l'écrit peut
produire le même refus ; le lancement continuait alors, mais ne pouvait plus être repris.

L'écriture et l'effacement réessaient maintenant pendant 3 secondes, la lecture pendant une demi-seconde. 4 tests ajoutés,
dont un qui ouvre vraiment le fichier et ne tourne que sous Windows.

## Suite

Il reste l'étape 08 (étape `parallel`, P5). La décision D9 demande d'abord si elle est utile pour les workflows actuels.
