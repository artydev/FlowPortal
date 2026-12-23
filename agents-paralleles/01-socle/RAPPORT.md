# Rapport · Étape 01 · Longues instructions, longs lancements

Date : 2026-12-23 · Statut : **fait** · Branche : `claude/project-thread-812l4t` (vers `evolution-agents`)

## En bref

Une étape `agent` accepte maintenant une instruction de n'importe quelle longueur utile, et un lancement peut durer plus de
10 minutes. Ces deux corrections servent aussi aux workflows actuels ; aucun YAML n'est à modifier.

| Sous-étape | Avant | Après |
| --- | --- | --- |
| 01.01 Longues instructions | refus HTTP 414 au-delà de 8 000 caractères encodés environ (un accent en compte 6) | 200 000 caractères arrivent entiers |
| 01.02 Longs lancements | à 10 minutes, erreur affichée, moteur toujours actif et second lancement accepté | le lancement va au bout ; un second est refusé tant qu'il tourne |

## 01.01 · L'instruction part en POST

- L'instruction voyage dans un formulaire, plus dans l'adresse. CSAgent l'acceptait déjà : rien à changer de son côté.
- `route`, `output_schema` et l'assistant du portail passent par le même code : ils en profitent aussi.
- En cas de refus, le message donne la raison de CSAgent. Avant, il accusait toujours la clé d'API, même pour une
  instruction trop longue.

## 01.02 · Plus de durée limite pour un lancement

- La surveillance des 10 minutes est supprimée. **Arrêter** et le `timeout` de chaque étape suffisent.
- Une personne garde 10 minutes pour répondre, comptées **depuis la question**. Avant, elles partaient du début du lancement :
  une validation demandée à la 9e minute n'en laissait qu'une.
- Sans réponse, le lancement est mis de côté et peut être repris, comme avant.

Deux défauts trouvés en chemin, corrigés aussi :

1. **Accord donné tard à un agent.** Au-delà de 3 minutes (le `timeout` de l'étape), la réponse arrivait trop tard et l'étape
   échouait. Le temps de réflexion de la personne ne compte plus dans ce délai.
2. **Interface classique.** Elle pouvait lancer un second workflow pendant le premier, par exemple après un rechargement de la
   page. Elle affiche maintenant « Un workflow est déjà en cours d'exécution ».

## Vérifications

| Contrôle | Avant | Après |
| --- | --- | --- |
| Suite du dépôt (`tests/test_*.py`) | 671 | **682**, 1 ignoré (11 tests ajoutés) |
| Tests JavaScript (`node --test tests/js/*.test.js`) | non relevé | 41/41 |
| `lancer_tests.py` de `evolution-graphe/` | non relevé | 50 sous-étapes OK, 1 manuelle |
| `engine.py --check` sur les 39 workflows et modèles | non relevé | aucune erreur |

- **Vrai CSAgent** (version `44e7a2a`, compilé sous Linux) avec un faux modèle : 50 000 lettres accentuées et 200 000
  caractères reçus à l'identique, accord et refus transmis, accord donné après le délai accepté. L'ancien code, au même
  endroit, donne bien l'erreur 414.
- **Navigateur** (Chromium, délai ramené à 3 s) : un lancement de 12 s va au bout dans l'interface classique, un second est
  refusé avec son message, aucune erreur JavaScript.

## À savoir

1. **Une étape réellement bloquée** garde le portail occupé jusqu'à **Arrêter**. Si l'étape ne peut pas être interrompue, il faut
   fermer le portail. C'est voulu : avant, un second lancement pouvait démarrer à côté du premier.
2. **Une instruction vide** est maintenant refusée par CSAgent (« Missing 'prompt' field ») au lieu d'être envoyée au modèle.
3. **La limite du modèle demeure** : une instruction plus longue que son contexte sera refusée par le fournisseur.
4. `docs/documentation_csflow.html`, `docs/index.html` et `docs/landing.html` disent encore qu'une validation sans réponse est
   rejetée. C'est faux depuis la reprise (étape 07 de `evolution-graphe`) ; seul `CSFLOW_LLM_GUIDE.md` est corrigé ici.
5. **Non essayé** : l'exécutable compilé.

## Essai sur le PC

**Fait par Artydev le 2026-12-23** (Windows, vrai modèle) : tout va bien, sans autre détail relevé. Pour le refaire, lancer la suite de tests, puis un workflow habituel avec une étape `agent` :

```
cd c:\temp\FlowPortal
py -m unittest discover -s tests -p "test_*.py"
```

## Correctif après la suite sous Windows (2026-12-23)

Sur 710 tests, `test_accord_donne_apres_le_delai_de_silence` a échoué une fois, puis réussi lancé seul. Cause très probable : le
faux CSAgent de ce test répondait à l'accord sans lire la requête, et Windows peut alors couper la connexion. Aucun autre faux
serveur de la suite ne faisait cela, et le vrai CSAgent lit toujours la requête : le programme n'est pas en cause.

Le faux CSAgent lit maintenant la requête, le test a une seconde de marge en plus, et un échec afficherait sa vraie raison au lieu
de « Workflow aborted ». La panne n'a pas été reproduite sous Windows ; provoquée sous Linux, la coupure fait bien échouer l'accord.

## Suite

Étape 02 : donner à chaque agent son propre processus CSAgent.
