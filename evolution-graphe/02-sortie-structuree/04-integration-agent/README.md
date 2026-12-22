# 02.04 · Intégration dans l'étape agent

Étape : [02 · Sortie structurée de l'étape agent (output_schema)](../README.md) · statut : à faire

## Objectif

Avec `output_schema`, l'étape `agent` envoie la consigne, valide la réponse et renvoie `{output, thoughts, data, status}`. Sans `output_schema`, rien ne change.

## Travail

1. Déclarer `output_schema` dans `@register("agent", params=…)`.
2. Si présent : `prompt = consigne(prompt, schema)` avant l'envoi.
3. Après `done` : `extraire_json(final)`, puis `valider` ; si valide, `data` = l'objet.
4. Le routage `next_if` sur `analyse.data.*` fonctionne déjà via `jsonlogic._var()`.

## Tests intermédiaires

Fichier : [`test_02_04_integration_agent.py`](test_02_04_integration_agent.py) (4 tests).

| Test | Vérifie |
| --- | --- |
| `IntegrationAgent.test_data_et_routage` | la réponse JSON va dans data et pilote next_if |
| `IntegrationAgent.test_gabarit_sur_data` | {{analyse.data.categorie}} est utilisable dans un message |
| `IntegrationAgent.test_consigne_envoyee` | le prompt envoyé contient la consigne JSON |
| `IntegrationAgent.test_sans_schema_inchange` | sans output_schema : prompt et résultat inchangés |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 02-sortie-structuree/04-integration-agent
```

## Fini quand

- [ ] tests verts
- [ ] démonstration `exemples/demo_classement.yaml` testée avec le vrai CSAgent
