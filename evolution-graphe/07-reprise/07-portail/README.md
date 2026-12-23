# 07.07 · Bouton Reprendre dans le portail

Étape : [07 · Sauvegarde et reprise d'un lancement](../README.md) · statut : fait

## Objectif

Les lancements « Arrêté » ou en erreur qui ont un `state.json` affichent **Reprendre** dans l'historique.

## Travail

1. `app.py` / `portal.py` : passer `checkpoint_dir` (dossier `sauvegardes/` à côté de l'exécutable, comme `runs.jsonl`).
2. L'enregistrement du lancement garde `run_id` pour retrouver la sauvegarde.
3. Bouton **Reprendre** : refusé pendant un autre lancement ; message clair si le YAML a changé (04) ou si une étape non rejouable était en cours (06).
4. Effacer la sauvegarde d'un lancement terminé avec succès.

## Vérification manuelle

- [x] arrêter un lancement pendant une validation humaine, fermer le portail, le rouvrir : **Reprendre** repart de la validation
- [x] modifier le YAML puis cliquer sur **Reprendre** : refus expliqué
- [x] un lancement réussi ne propose pas **Reprendre** et sa sauvegarde est supprimée

## Fini quand

- [x] vérification manuelle faite

## Réalisation (2026-12-23)

- `app.portal_resume(id, force)` ; l'historique porte `run_id`, `resumed` et, à la lecture, `resumable`.
- Le bouton est dans le résultat d'un lancement et dans le bilan du panneau. L'historique affiche « à reprendre ».
- Un lancement repris donne une nouvelle ligne d'historique, avec les étapes déjà faites et le chemin complet.
- **Portail fermé ou planté pendant un lancement** : rien n'était enregistré. À la réouverture, le lancement est
  retrouvé dans `sauvegardes/` et ajouté avec le statut « Interrompu » (`Portal.retrouver_interrompus`).
- **Validation sans réponse** : au bout de 10 minutes, le moteur suivait `on_reject` comme si quelqu'un avait refusé.
  Le lancement s'arrête maintenant sur l'étape et peut être repris.
- La sauvegarde d'un lancement terminé est effacée, y compris s'il finit par un refus.
- Vérification faite dans Chromium sous Linux, avec un portail réellement tué (SIGKILL) pendant une validation.
  Arrêt puis réouverture : test automatique.
- 13 tests Python (`tests/test_reprise_portail.py`) et 2 tests JavaScript ajoutés.
