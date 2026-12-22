# 00.01 · Tests de non-régression du moteur actuel

Étape : [00 · Socle commun](../README.md) · statut : fait

## Objectif

Figer le comportement actuel du routage et des garde-fous avant d'y toucher. Ces tests passent **dès aujourd'hui** et doivent rester verts à chaque étape.

## Travail

1. Copier ces tests dans `tests/test_engine.py` (ou les garder ici et les lancer à chaque étape).
2. Vérifier qu'ils passent sur la branche principale avant toute modification.

## Tests intermédiaires

Fichier : [`test_00_01_non_regression.py`](test_00_01_non_regression.py) (4 tests).

| Test | Vérifie |
| --- | --- |
| `NonRegression.test_next_if_choisit_la_premiere_branche_vraie` | next_if suit la première branche vraie (ROUGE -> escalade) |
| `NonRegression.test_branche_par_defaut` | une branche sans when sert de défaut |
| `NonRegression.test_boucle_infinie_arretee_par_max_step_runs` | une boucle sans fin est arrêtée par MAX_STEP_RUNS |
| `NonRegression.test_ctx_contient_le_resultat_de_chaque_etape` | chaque étape écrit son résultat dans ctx[id] |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 00-socle/01-non-regression
```

## Fini quand

- [x] tous les tests passent sur le code actuel
- [x] ils sont lancés à chaque fin d'étape

## Réalisation (2026-12-21)

- Les 4 tests sont copiés dans `tests/test_engine.py`, classe `NonRegressionRoutageTests`, écrits sans
  `_commun.py` pour que la suite du dépôt reste autonome. Ils tournent donc à chaque
  `py -m unittest discover -s tests -p "test_*.py"`, en plus de `lancer_tests.py`.
- Le test de la boucle infinie vérifie aussi qu'aucun `workflow_done` n'est émis.
- Le bloc `if __name__ == "__main__"` de `tests/test_engine.py`, placé au milieu du fichier,
  est déplacé à la fin : lancé directement, le fichier exécute maintenant toutes ses classes.
- Vérifié sur le code actuel : 4/4 ici, 390/390 dans la suite existante, `engine.py --check` sans
  erreur sur les 35 workflows de `workflows/`.
