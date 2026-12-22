# 04 · Étape workflow : un workflow comme sous-graphe

Référence : **P3** du document « FlowPortal : évolutions vers un moteur de graphe d'orchestration LLM » · Phase 2 · composition · statut : fait

## Objectif

Appeler un autre workflow comme une étape, avec ses propres entrées, pour ne plus recopier les parties
communes (lecture de mails, inventaire, rapport). Le sous-workflow partage les rappels du parent
(événements, validations, saisies, arrêt, bac à sable) ; sa sortie est le message de son étape `end`
et son `ctx` est lisible par `{{appel.steps.<id>.output}}`.

## Dépend de

00 · socle (run() renvoie un résultat, chemins imbriqués)

## Fichiers touchés

- `nodes/workflow_node.py` (nouveau)
- `nodes/__init__.py` (import)
- `engine.py` (profondeur, préfixe des événements)
- `schema.py`
- `portal.py`, `ui/portal.html` (étapes imbriquées)

## Sous-étapes

| # | Sous-étape | Tests | Statut |
| --- | --- | --- | --- |
| 01 | [Nœud workflow : appel et sortie](01-noeud-workflow/README.md) | 2 | fait |
| 02 | [Événements de l'enfant transmis au parent](02-evenements/README.md) | 2 | fait |
| 03 | [Erreur dans l'enfant](03-erreurs-enfant/README.md) | 2 | fait |
| 04 | [Garde-fous : appels circulaires, profondeur, fichier absent](04-garde-fous/README.md) | 3 | fait |
| 05 | [Arrêt propagé à l'enfant](05-annulation/README.md) | 1 | fait |
| 06 | [Validation par schema.py](06-schema/README.md) | 3 | fait |

Lancer tous les tests de l'étape :

```
python evolution-graphe/lancer_tests.py 04-sous-workflow
```

## Exemples

- [`exemples/parent.yaml`](exemples/parent.yaml)

## Points d'attention

- Chemin du sous-workflow : relatif au dossier du workflow parent (comme `script:` des étapes python).
- Le portail n'exécute qu'un workflow à la fois : le sous-workflow tourne dans le même fil, pas en parallèle.

Bilan : [RAPPORT.md](RAPPORT.md).

## Définition de « fini »

- [x] les 6 sous-étapes sont terminées
- [x] la suite existante passe toujours (`py -m unittest discover -s tests -p "test_*.py"`)
- [x] un workflow existant découpé en un parent et un sous-workflow (`weather-2.yaml` avec `weather-ville.yaml` ; la lecture des mails Outlook, proposée au départ, ne pouvait pas être testée ici)
