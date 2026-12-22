# 02.03 · Consigne ajoutée au prompt

Étape : [02 · Sortie structurée de l'étape agent (output_schema)](../README.md) · statut : fait

## Objectif

`sortie_structuree.consigne(prompt, schema)` ajoute au prompt la demande de répondre par un seul objet JSON conforme.

## Travail

1. Garder le prompt d'origine en tête, puis la consigne et le schéma (JSON indenté).
2. Préciser : un seul objet JSON, sans texte autour, dans un bloc ```json.
3. Pour la relance, `consigne(prompt, schema, erreurs=[...])` rappelle les erreurs de la tentative précédente.

## Tests intermédiaires

Fichier : [`test_02_03_consigne.py`](test_02_03_consigne.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `Consigne.test_contient_prompt_et_schema` | la consigne garde le prompt et contient le schéma |
| `Consigne.test_rappel_des_erreurs` | en relance, les erreurs précédentes sont rappelées |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 02-sortie-structuree/03-consigne
```

## Fini quand

- [x] tests verts

## Réalisation (2026-12-22)

- Le prompt reste en tête, inchangé ; suivent la demande d'un seul objet JSON dans un bloc ```json et le
  schéma indenté (accents lisibles).
- En relance, les erreurs sont listées et CSAgent est prié de ne pas refaire un travail déjà fait
  (fichiers écrits, commandes lancées), seulement de corriger sa réponse.
- 2 tests ajoutés (classe `ConsigneTests`).
