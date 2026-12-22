# 07.01 · Écriture de state.json

Étape : [07 · Sauvegarde et reprise d'un lancement](../README.md) · statut : à faire

## Objectif

Avec `checkpoint_dir`, le moteur écrit `<checkpoint_dir>/<run_id>/state.json` pendant le lancement.

## Travail

1. Ajouter le paramètre `checkpoint_dir=None` à `WorkflowEngine` (rien n'est écrit sans lui).
2. Créer `sauvegarde.py` : `ecrire(dossier, run_id, etat)` en écriture atomique (fichier temporaire puis `os.replace`), comme `Portal.save_yaml`.
3. Contenu : `current_id` (étape suivante), `ctx`, `step_num`, `visits`, `yaml_sha256`, `en_cours` (étape démarrée et pas finie, sinon null).
4. Rendre `run_id` unique (suffixe aléatoire court ou compteur).

## Tests intermédiaires

Fichier : [`test_07_01_ecriture.py`](test_07_01_ecriture.py) (3 tests).

| Test | Vérifie |
| --- | --- |
| `Ecriture.test_fichier_ecrit` | state.json existe à la fin du lancement |
| `Ecriture.test_empreinte_du_yaml` | yaml_sha256 est l'empreinte SHA-256 du fichier |
| `Ecriture.test_rien_sans_parametre` | sans checkpoint_dir, aucun fichier n'est écrit |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 07-reprise/01-ecriture
```

## Fini quand

- [ ] tests verts
