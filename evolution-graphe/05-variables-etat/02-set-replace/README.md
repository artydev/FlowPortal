# 05.02 · set: avec la règle replace

Étape : [05 · Variables d'état (state: et set:)](../README.md) · statut : à faire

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

- [ ] tests verts
