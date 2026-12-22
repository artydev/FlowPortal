# Rapport · Étape 02 · Sortie structurée de l'étape agent (output_schema)

Date : 2026-12-22 · Statut : **fait** · Branche : `claude/project-thread-657gse` (vers `evolution-graphe`)

## En bref

Une étape `agent` peut maintenant renvoyer un objet JSON vérifié. Avant, pour router sur sa réponse, il
fallait chercher un mot dans un texte libre.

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

L'objet se lit aussi dans les gabarits : `{{analyse.data.categorie}}`. Une étape sans `output_schema` envoie
le même prompt et donne le même résultat qu'avant.

| Sous-étape | Résultat | Tests |
| --- | --- | --- |
| 02.01 Validation | erreurs en français avec le chemin du champ | 6/6 |
| 02.02 Extraction | JSON retrouvé dans un texte ou un bloc ```` ```json ```` | 5/5 |
| 02.03 Consigne | demande de JSON et schéma ajoutés au prompt | 2/2 |
| 02.04 Étape agent | objet vérifié dans `data` | 4/4 |
| 02.05 Relance | une relance avec les erreurs, puis échec | 2/2 |
| 02.06 Contrôle par `--check` | schéma mal écrit signalé avant l'exécution | 3/3 |

Le code est dans un nouveau module, `sortie_structuree.py`, sans dépendance externe. L'étape `route` (06)
le réutilisera.

## Comportement

- **Réponse conforme** : `data` contient l'objet, `output` garde le texte complet de CSAgent.
- **Réponse non conforme** : CSAgent est relancé une fois, avec la liste des erreurs
  (« urgence : 7 > maximum 5 »). Le portail affiche un avertissement.
- **Second échec** : l'étape est en erreur ; le message dit ce qui manque et cite la réponse reçue.
  `continue_on_error` s'applique.
- **Panne de CSAgent ou arrêt demandé** : pas de relance.
- **Réponse coupée** : elle est redemandée. Le moteur ne prend ni un morceau d'objet, ni une version antérieure.

## Contrôles de `--check`

| Cas | Niveau |
| --- | --- |
| type non géré, ou racine autre que `object` | erreur |
| `required`, `properties` ou `enum` mal formés | erreur |
| valeur d'`enum` contraire au type, borne non numérique, `minimum` > `maximum` | erreur |
| mot-clé JSON Schema non géré (`pattern`…) | avertissement |
| champ de `required` absent de `properties` | avertissement |
| `yes`, `no`, `on`, `off` sans guillemets (YAML lit `true` / `false`) | avertissement dans `enum`, erreur comme nom de champ |

## Démo et documentation

- `workflows/demo_classement.yaml` : CSAgent classe un ticket, le workflow l'escalade si l'urgence vaut 4 ou 5.
- `README.md`, `CSFLOW_LLM_GUIDE.md` et `REFERENCE.md` (à la main) décrivent `output_schema` ;
  `csflow.schema.json` est régénéré.

## Vérifications

| Contrôle | Avant | Après |
| --- | --- | --- |
| `python evolution-graphe/lancer_tests.py 02-sortie-structuree` | 1/22 | **22/22** |
| Suite du dépôt (`tests/test_*.py`) | 421/421 | **451/451** (30 tests ajoutés) |
| Tests JavaScript (`node --test tests/js/core.test.js`) | 24/24 | 24/24 |
| `python engine.py --check` sur les workflows | aucune erreur (35) | aucune erreur (36) |
| Étapes 00 et 01 de `lancer_tests.py` | 12/12, 15/15 | identiques |

`valider()` a aussi été comparé à la bibliothèque `jsonschema` sur 40 000 cas tirés au hasard : même verdict
à chaque fois. Seul écart voulu, hors de ces cas : `4.0` est refusé pour un `integer`.

Ces tests utilisent un faux CSAgent. La démo a aussi été lancée une fois par Artydev avec le vrai (Windows, modèle
`deepseek-v4-flash`) : réponse conforme au premier essai (bug, urgence 5), puis escalade. La relance n'a donc pas
été observée avec un vrai modèle, et l'affichage du portail n'a pas été vérifié dans un navigateur.

## À relire

1. **Autres modèles** : la démo n'a été lancée qu'avec `deepseek-v4-flash`. Relancez-la si vous changez de modèle :
   `python engine.py workflows/demo_classement.yaml`.
2. **Décision D3** : validation maison plutôt que `jsonschema`, pour ne rien changer à la compilation Nuitka.
3. **Décision D4** : une seule relance, fixée dans le code (`MAX_RELANCES`), pas réglable dans le YAML.
   Avec `max_visits: 3`, une étape peut donc appeler CSAgent 6 fois.
4. **Relance et fichiers** : si l'agent écrit des fichiers en plus de répondre, la relance lui demande de ne pas
   refaire ce travail, sans garantie. Mieux vaut réserver `output_schema` aux étapes qui analysent ou décident.
5. **Longueur du prompt** : le schéma voyage dans l'URL. Pour la démo, le prompt passe de 29 à 443 caractères,
   hors texte du ticket (915 une fois encodé) ; gardez les schémas courts.

## Suite

L'étape 03 (vue graphe, P7) est débloquée depuis 01. Avec 02 et 03, l'étape 06 (`route`, P8) le sera aussi.
