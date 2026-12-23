# Rapport · Étape 06 · Étape `route`

Date : 2026-12-22 · Statut : **fait** · Branche : `claude/project-thread-k0l3a8` (vers `evolution-graphe`)

## En bref

CSAgent peut maintenant choisir la suite d'un workflow, mais seulement parmi les branches écrites dans le fichier :

```yaml
- id: aiguillage
  type: route
  question: "Quel traitement pour cette demande ? {{demande}}"
  choices:                                      # id d'étape : quand la choisir
    analyse_code: "question sur du code source ou une erreur"
    recherche_doc: "question sur la documentation ou une procédure"
    humain: "demande ambiguë ou sensible"
  default: humain
```

Il répond par l'un des choix et donne sa raison, lisible avec `{{aiguillage.raison}}`. Il ne peut créer ni étape, ni lien.

| Sous-étape | Résultat | Tests |
| --- | --- | --- |
| 06.01 Choix | le moteur va à l'étape choisie, la raison est gardée | 2/2 |
| 06.02 Hors liste | une relance, puis `default` avec un avertissement | 2/2 |
| 06.03 Consigne | question, choix décrits un par un, demande de JSON | 1/1 |
| 06.04 Contrôle | `--check` vérifie `question`, `choices` et `default` | 4/4 |
| 06.05 Graphe | une flèche par choix, raison au survol de la flèche suivie | 1/1 |

Le code est dans `nodes/route_node.py`. Il partage avec l'étape `agent` l'échange JSON vérifié de l'étape 02
(`agent_node.demander_json`).

## Comportements à connaître

- **Réponse hors liste ou illisible** : redemandée une fois, puis `default`. Le workflow ne s'arrête pas ; l'avertissement
  est dans l'historique.
- **CSAgent injoignable ou en erreur** : l'étape est en erreur et le workflow s'arrête. Avec `continue_on_error`, il va à
  `default`.
- **Sans `default`** : le premier choix de la liste sert de défaut, et `--check` le signale.
- **Étape sautée** (`skip_if`) : la branche par défaut est suivie, sans appeler CSAgent.
- **`next` et `next_if`** sont sans effet sur une route (`--check` le signale).
- **Boucles** : une route dans une boucle sans `max_visits` est signalée, comme un `agent`.

## Vérifications

| Contrôle | Avant | Après |
| --- | --- | --- |
| `python evolution-graphe/lancer_tests.py 06-etape-route` | 0/10 | **10/10** |
| Suite du dépôt (`tests/test_*.py`) | 544/544 | **572/572** (28 tests ajoutés, `tests/test_route.py`) |
| Tests JavaScript (`node --test tests/js/*.test.js`) | 37/37 | **38/38** |
| `python engine.py --check` sur les workflows | aucune erreur (37) | aucune erreur (38) |
| Étapes 00 à 05 de `lancer_tests.py` | toutes OK | toutes OK |

`workflows/tri_demandes.yaml` a été lancé depuis le portail dans Chromium avec un **faux CSAgent** : choix, raison et
chemin parcouru s'affichent, sans erreur JavaScript.

## À relire

1. **Erreur de CSAgent** : la feuille de route ne parlait que des réponses invalides. J'ai gardé l'arrêt quand CSAgent ne
   répond pas du tout, pour ne pas prendre une panne pour une décision.
2. **Phrase ajoutée à la question** : « Tu dois seulement choisir : ne traite pas la demande ». Sans elle, CSAgent, qui a
   des outils, pourrait commencer le travail.
3. **Raison facultative** : un bon choix sans raison est accepté, sans relance.
4. **Exemple corrigé** : `exemples/tri_demandes.yaml` était refusé par `--check` (`user_input` attend `prompt`).
5. **Le texte de la demande est lu par CSAgent** : une demande malveillante peut influencer le choix, pas sortir de la
   liste. Une action engageante doit rester derrière une étape `human_approval`.
6. **Non essayés** : le vrai CSAgent et l'exécutable compilé.

Pour l'essai réel : lancer `workflows/tri_demandes.yaml` et changer l'entrée `demande`.

## Suite

La phase 2 (étapes 04 à 06) est terminée. La prochaine étape est la 07 (sauvegarde et reprise d'un lancement, P4).
