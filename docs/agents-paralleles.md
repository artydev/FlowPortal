# Faire travailler plusieurs agents en même temps

Une étape `parallel` peut lancer jusqu'à **trois agents à la fois**. Chacun a son propre CSAgent, **en lecture seule**, arrêté dès qu'il a
répondu. Il faut CSAgent 0.9.24 ou plus récent.

Exemple prêt à lancer : `workflows/revue_parallele.yaml`. Trois agents relisent un fichier (sécurité, performance, lisibilité), un
quatrième réunit leurs avis dans `tmp/revue_parallele.md`. Changez l'entrée `fichier` pour relire le vôtre.

## Quand s'en servir

| Situation | Choix |
| --- | --- |
| Plusieurs avis sur un même document, chacun avec son angle | **agents en parallèle** |
| La même question sur plusieurs fichiers ou plusieurs sites | **agents en parallèle** |
| Chaque question dépend de la réponse précédente | étapes `agent` qui se suivent |
| L'agent doit écrire un fichier ou lancer une commande | étape `agent` ordinaire |
| Des appels d'API ou des scripts, sans réflexion | `parallel` avec `http_get`, `python`… : plus rapide et gratuit |

Trois agents répondent plus vite que l'un après l'autre, mais **ne coûtent pas moins cher** : chacun relit le fichier et consomme ses
propres jetons.

## Écrire l'instruction d'une branche

**Un agent de branche ne connaît que son `prompt`.** Il ne voit ni la conversation du portail, ni les étapes précédentes, ni les autres
branches. Une instruction complète contient :

1. **quoi lire** : le chemin du fichier, relatif au dossier de FlowPortal (`{{fichier}}`), ou le texte lui-même (`{{etape.output}}`) ;
2. **quoi chercher**, et seulement cela : trois instructions trop proches donnent trois fois le même avis ;
3. **sous quelle forme répondre** : nombre de remarques, numéro de ligne, langue ;
4. **que faire s'il ne trouve rien** : le dire, sans inventer.

L'étape suivante lit chaque réponse avec `{{revue.securite.output}}`. Pour tester une valeur (gravité, note), ajoutez un `output_schema` à
la branche et lisez `{{revue.securite.data.gravite}}`.

## Suivre et arrêter

- Pendant le travail, chaque branche montre la dernière réflexion de son agent et l'outil qu'il utilise. L'infobulle montre la
  suite du texte (500 caractères au plus).
- **Arrêter** arrête tous les agents. **Reprendre** refait toute l'étape `parallel`.
- Si un agent échoue, les autres finissent, puis l'étape est en erreur. Avec `continue_on_error: true`, la suite a lieu quand même :
  ajoutez alors `{{revue.output}}` à l'instruction de synthèse, pour qu'elle sache quel avis manque.
- Le journal d'un agent en échec est gardé dans `tmp/agents/`.
