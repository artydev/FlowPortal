# Rapport · Étape 00 · Socle commun

Date : 2026-12-21 · Statut : **fait** · Branche : `claude/project-thread-0dhxpf` (vers `evolution-graphe`)

## En bref

L'étape 00 prépare le moteur aux évolutions P1 à P8 sans changer le comportement des workflows
existants. Quatre commits : le dossier de suivi, puis un commit par sous-étape.

| Sous-étape | Résultat | Tests |
| --- | --- | --- |
| 00.01 Tests de non-régression | comportement actuel figé, aucun changement du moteur | 4/4 |
| 00.02 Chemins imbriqués dans les gabarits | `{{analyse.data.tags.0}}` fonctionne | 5/5 |
| 00.03 `run()` renvoie un résultat | `{status, message, step_id, ctx}` | 3/3 |

## 00.01 · Tests de non-régression

- Les 4 tests qui figent le routage (`next_if`, branche par défaut, `MAX_STEP_RUNS`, `ctx`) sont
  aussi copiés dans `tests/test_engine.py` (classe `NonRegressionRoutageTests`) : la suite normale
  du dépôt les lance à chaque fois.
- Aucun changement du comportement du moteur.
- Petit nettoyage : le bloc `if __name__ == "__main__"` de `tests/test_engine.py`, placé au milieu
  du fichier, est déplacé à la fin.

## 00.02 · Chemins imbriqués dans les gabarits `{{…}}`

- `{{…}}` lit désormais des champs imbriqués, par exemple `{{analyse.data.categorie}}`, ou un
  élément de liste avec `{{analyse.data.tags.0}}`.
- Les chemins se résolvent comme `{"var": …}` dans `next_if` (même fonction, `jsonlogic._var()`) :
  routage et gabarits lisent les mêmes chemins.
- Un chemin absent donne une chaîne vide, comme un champ absent aujourd'hui.
- Un champ dont le nom contient un point reste lisible comme avant (il est prioritaire).
- Dans `transform` et `skip_if`, la valeur reste une valeur Python : `len({{a.value.tags}})` vaut 2.
- ⚠ **Seul changement visible** : un dictionnaire ou une liste inséré dans un texte est rendu en
  JSON compact (`["ui","urgent"]`) au lieu de la représentation Python (`['ui', 'urgent']`).
  Aucun des 35 workflows de `workflows/` n'est concerné.

## 00.03 · `run()` renvoie un résultat

- `WorkflowEngine.run()` renvoie `{status, message, step_id, ctx}`, avec `status` égal à `done`,
  `error` ou `cancelled`.
- `step_id` (où le lancement s'est terminé) s'ajoute à ce que prévoyait la feuille de route :
  P3 (sous-workflows) et P4 (reprise) en auront besoin.
- Les événements émis sont inchangés. `app.py`, `mcp_server.py` et la ligne de commande ignorent la
  valeur renvoyée : ils se comportent exactement comme avant.
- Le détail de chaque cas de sortie est dans [03-resultat-run/README.md](03-resultat-run/README.md).

## Documentation (en français)

- `README.md`, `REFERENCE.md` et `CSFLOW_LLM_GUIDE.md` mis à jour (chemins imbriqués, résultat de `run()`).
- Section « Réalisation » ajoutée au README de chaque sous-étape.
- Étape 00 cochée dans `AVANCEMENT.md`, avec une ligne par sous-étape dans le journal.

## Vérifications

| Contrôle | Avant | Après |
| --- | --- | --- |
| `python evolution-graphe/lancer_tests.py 00-socle` | 6/12 | **12/12** |
| Suite du dépôt (`python -m unittest discover -s tests -p "test_*.py"`) | 386/386 | **403/403** (17 tests ajoutés) |
| `python engine.py --check` sur les 35 workflows | aucune erreur | aucune erreur |
| Étapes 01 à 08 de `lancer_tests.py` | 2, 1, 1, 0, 0, 0, 1, 0 verts | identiques |

## À relire

Le rendu en JSON compact des dictionnaires et listes dans un texte (00.02) est le seul point qui
mérite un second regard.

## Suite

L'étape 01 (`max_visits`, P1) peut commencer : elle dépend seulement de 00.
