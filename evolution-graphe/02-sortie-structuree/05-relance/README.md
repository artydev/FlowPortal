# 02.05 · Relance si la réponse n'est pas conforme

Étape : [02 · Sortie structurée de l'étape agent (output_schema)](../README.md) · statut : fait

## Objectif

Si la réponse ne contient pas de JSON valide, une seule relance est faite avec les erreurs ; un second échec donne `status: error` avec un message clair.

## Travail

1. Après un échec d'extraction ou de validation, renvoyer `consigne(prompt, schema, erreurs)`.
2. Limiter à une relance (paramètre `max_retries`, défaut 1 : à discuter).
3. En échec final : `output` explique ce qui manque, `status: error` (donc `continue_on_error` s'applique).

## Tests intermédiaires

Fichier : [`test_02_05_relance.py`](test_02_05_relance.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `Relance.test_relance_reussie` | une première réponse invalide est relancée une fois |
| `Relance.test_echec_final` | deux réponses invalides : status error |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 02-sortie-structuree/05-relance
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-22)

- La relance reprend la consigne complète et la liste des erreurs. Le portail et le terminal affichent un
  avertissement « réponse non conforme…, CSAgent est relancé ».
- Second échec : `output` liste ce qui manque et cite la réponse reçue (500 caractères au plus),
  `status: error`, pas de `data`. `continue_on_error` s'applique.
- Une erreur de CSAgent (injoignable, clé, délai, `error`) n'est pas relancée, et un arrêt demandé entre
  les deux appels est respecté.
- `thoughts` contient les réflexions des deux essais.
- La limite est une constante, `MAX_RELANCES = 1`, pas un mot-clé YAML (décision D4, à confirmer).
- Avec `max_visits`, un passage peut donc coûter deux appels à CSAgent.
- 5 tests ajoutés (classe `AgentTests`).
