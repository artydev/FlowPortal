# Rapport · Étape 03 · Vue graphe dans le portail

Date : 2026-12-22 · Statut : **fait** · Branche : `claude/project-thread-om99hu` (vers `evolution-graphe`)

## En bref

Le portail dessine maintenant le graphe d'un workflow, à partir de son YAML. Un onglet **Graphe** apparaît à deux endroits :

- **dans le panneau d'un workflow** : étapes, branches avec leur condition, boucles en ambre avec leur limite. Pendant
  un lancement, l'étape en cours est mise en évidence et les étapes sautées sont grisées ;
- **dans le résultat d'un lancement** : le chemin parcouru est surligné, avec le nombre de passages (« ×2 »).

| Sous-étape | Résultat | Tests |
| --- | --- | --- |
| 03.01 Nœuds et arêtes | `Portal.graph(nom)`, conditions écrites en clair (« statut = ROUGE ») | 5/5 |
| 03.02 Boucles | `cycles` et `max_visits` dans le graphe | 3/3 |
| 03.03 Démarrage | `workflow_start` transmet `next_if` | 1/1 |
| 03.04 Chemin | `path` dans `runs.jsonl`, 500 étapes au plus | 1/1 |
| 03.05 Onglet Graphe | dessin SVG, suivi en direct, chemin d'un lancement passé | 2/2 |

## Organisation du code

| Fichier | Rôle |
| --- | --- |
| `schema.py` (`aretes`, `cycles`) | liens et boucles, partagés avec `--check` |
| `jsonlogic.py` (`resume`) | une règle en texte lisible |
| `portal.py` (`graph`) | nœuds, arêtes et boucles pour l'interface |
| `ui/graph-layout.js` | positions des étapes et tracé des flèches, sans DOM |
| `ui/graph-view.js` | dessin SVG et mise à jour des états |

Pour passer à dagre, il suffit de réécrire `layoutGraph()` en gardant la forme de son résultat, décrite dans le fichier.
Ses tests vérifient des propriétés (rien ne se chevauche, rien ne sort du cadre) et resteraient valables.

## Aussi corrigé

L'interface classique ne recevait pas `next_if` : son graphe ignorait les branches et reliait chaque étape à la
suivante du fichier. Elle dessine maintenant les bonnes branches.

## Vérifications

| Contrôle | Avant | Après |
| --- | --- | --- |
| `python evolution-graphe/lancer_tests.py 03-vue-graphe` | 1/12 | **12/12** |
| Suite du dépôt (`tests/test_*.py`) | 451/451 | **469/469** (18 tests ajoutés) |
| Tests JavaScript (`node --test tests/js/*.test.js`) | 24/24 | **35/35** (11 tests ajoutés) |
| `python engine.py --check` sur les workflows | aucune erreur | aucune erreur |
| Étapes 00, 01 et 02 de `lancer_tests.py` | 49/49 | identiques |

La disposition est aussi testée sur 300 graphes tirés au hasard : aucune étape n'en recouvre une autre et aucune flèche
ne passe sur une étape.

Vérifié à la main dans Chromium, application lancée depuis les sources :

- les 36 workflows livrés s'affichent sans texte qui déborde ni erreur JavaScript ;
- `demo_routing.yaml` montre ses trois branches, `demo_autofix.yaml` sa boucle avec « max 3 » ;
- un workflow d'essai avec boucle, étape sautée et validation humaine a été lancé, suivi en direct, puis relu dans l'historique ;
- thèmes clair et sombre, largeurs de 1440, 720 et 390 px (à 390 px, le graphe défile horizontalement) ;
- aucune requête vers Internet.

## À relire

1. **Exécutable compilé** : non construit ici. Le dossier `ui` est embarqué en entier, donc rien à changer dans les
   scripts, mais il faut l'ouvrir une fois.
2. **`demo_autofix.yaml`** : dessiné, pas lancé, car il demande le vrai CSAgent.
3. **Anciens lancements** : ils n'ont pas de `path`. Le graphe montre alors l'état des étapes, sans le chemin, et le dit.
4. **Workflow modifié** : un lancement passé est affiché sur le YAML actuel. Un message prévient si les étapes ont changé,
   pas si seuls les liens ont changé.
5. **Textes longs** : un nom d'étape tient sur deux lignes de 20 caractères ; le texte complet s'affiche au survol.

## Suite

L'étape 06 (`route`, P8) est débloquée : ses arêtes passeront par `schema.aretes()`. Dans l'ordre de la feuille de route, la
prochaine est la 04 (sous-workflow, P3).
