# 07.07 · Bouton Reprendre dans le portail

Étape : [07 · Sauvegarde et reprise d'un lancement](../README.md) · statut : à faire

## Objectif

Les lancements « Arrêté » ou en erreur qui ont un `state.json` affichent **Reprendre** dans l'historique.

## Travail

1. `app.py` / `portal.py` : passer `checkpoint_dir` (dossier `sauvegardes/` à côté de l'exécutable, comme `runs.jsonl`).
2. L'enregistrement du lancement garde `run_id` pour retrouver la sauvegarde.
3. Bouton **Reprendre** : refusé pendant un autre lancement ; message clair si le YAML a changé (04) ou si une étape non rejouable était en cours (06).
4. Effacer la sauvegarde d'un lancement terminé avec succès.

## Vérification manuelle

- [ ] arrêter un lancement pendant une validation humaine, fermer le portail, le rouvrir : **Reprendre** repart de la validation
- [ ] modifier le YAML puis cliquer sur **Reprendre** : refus expliqué
- [ ] un lancement réussi ne propose pas **Reprendre** et sa sauvegarde est supprimée

## Fini quand

- [ ] vérification manuelle faite
