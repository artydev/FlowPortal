# 05.02 · set: avec la règle replace

Étape : [05 · Variables d'état (state: et set:)](../README.md) · statut : fait

## Objectif

`set:` sur une étape met à jour des variables après son exécution, valeurs résolues avec les gabarits.

## Travail

1. Après le stockage du résultat dans `ctx[id]`, appliquer chaque entrée de `set:`.
2. Résoudre les chaînes avec `resolve` ; convertir selon le `type` déclaré ("3" → 3 pour integer).
3. Une étape en erreur n'applique `set:` que si `continue_on_error` est vrai.
4. Une étape sautée (`skip_if`) n'applique pas `set:`.

## Tests intermédiaires

Fichier : [`test_05_02_set_replace.py`](test_05_02_set_replace.py) (3 tests).

| Test | Vérifie |
| --- | --- |
| `SetReplace.test_replace_avec_gabarit` | set: remplace la valeur par le gabarit résolu |
| `SetReplace.test_conversion_de_type` | la valeur est convertie selon le type déclaré |
| `SetReplace.test_etape_sautee` | une étape sautée n'applique pas set: |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 05-variables-etat/02-set-replace
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-22)

- `etat.convertir()` accepte « 42 » ou 42.0 pour un entier, « True » ou « 1 » pour un booléen, un texte JSON pour une
  liste ou un dictionnaire. Le reste est refusé avec un message en français (« 3,5 » ou « oui », par exemple).
- Valeur impossible à convertir, cas non prévu par la feuille de route : l'étape est en erreur et le workflow s'arrête.
  Avec `continue_on_error`, il continue avec un avertissement. Dans les deux cas aucune variable du bloc ne change.
- Les valeurs d'un même `set:` sont toutes calculées sur l'état d'avant l'étape : l'ordre des lignes ne compte pas.
- Un texte fait d'un seul gabarit garde le type de sa valeur (`"{{a.data.tags}}"` reste une liste).
- `set:` fonctionne aussi sur l'étape `end`. Un parent lit l'état d'un sous-workflow avec `{{appel.steps.state.nom}}`.
- 9 tests ajoutés (classes `ConversionTests` et `SetTests`).
