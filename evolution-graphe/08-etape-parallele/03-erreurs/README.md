# 08.03 · Échec d'une branche

Étape : [08 · Étape parallel](../README.md) · statut : fait

## Objectif

Si une branche échoue, l'étape `parallel` est en erreur (les autres branches vont jusqu'au bout) ; `continue_on_error` s'applique à l'étape entière.

## Travail

1. Attendre toutes les branches, puis `status: error` si l'une a échoué.
2. `output` liste les branches en échec.

## Tests intermédiaires

Fichier : [`test_08_03_erreurs.py`](test_08_03_erreurs.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `Erreurs.test_etape_en_erreur` | une branche en échec met l'étape en erreur et arrête le workflow |
| `Erreurs.test_continue_on_error` | avec continue_on_error, le workflow continue |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 08-etape-parallele/03-erreurs
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-23)

- `output` donne les branches en échec et leur raison : `1 branche en échec sur 2 : ko (disque plein)`.
- Une exception dans un nœud (adresse invalide, délai dépassé) devient l'échec de sa branche ; les autres continuent.
- Tests : classe `ErreursTests`.
