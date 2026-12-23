# 07 · Plusieurs accords en même temps

Phase 3, facultative · statut : à faire · dépend de : 05

## Objectif

Permettre à plusieurs agents de demander un accord, sans jamais confondre les réponses. Nécessaire avant de laisser des agents écrire.

## Situation actuelle

`app.py` ne retient qu'une demande (`_approval_event`). Avec deux demandes, la réponse va à la dernière, et la première finit en refus.

## Sous-étapes

### 07.01 · Un numéro par demande

`resolve_approval(numero, reponse)` au lieu de `resolve_approval(reponse)`. Une réponse à une demande déjà fermée est sans effet.

| Test prévu | Vérifie |
| --- | --- |
| deux demandes, réponses croisées | chacune reçoit la sienne |

### 07.02 · Une file dans le portail

Les demandes s'affichent l'une sous l'autre, avec la branche et l'action (« revue/securite veut écrire rapport.md »). Pas de bouton
« tout approuver ».

| Test prévu | Vérifie |
| --- | --- |
| JavaScript | répondre à l'une laisse l'autre affichée |

### 07.03 · Attente et arrêt

Un agent qui attend n'arrête pas les autres. Sans réponse après 10 minutes, le lancement est mis de côté **une fois les autres agents
finis**. **Arrêter** ferme toutes les demandes.

| Test prévu | Vérifie |
| --- | --- |
| une demande sans réponse | les autres agents vont au bout |
| **Arrêter** | aucune demande ne reste affichée |

### 07.04 · `human_approval` dans une branche

À décider alors : la même file le permettrait.

## Fini quand

- [ ] essai réel : deux agents demandent un accord en même temps, l'un est accepté, l'autre refusé
