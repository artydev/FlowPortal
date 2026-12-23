# Rapport · Étape 00 · Essai sur le PC et décisions

Date : 2026-12-23 · Statut : **fait**

## En bref

**Le parallélisme est utile avec le vrai modèle** : trois agents répondent en 2,6 s ensemble, contre 6,7 s l'un après l'autre. La
limite de 3 agents (A3) est confirmée : aucune alerte du fournisseur, 6 réponses correctes sur 6.

## Mesures

PC d'Artydev : Windows 11, 20 processeurs logiques, `csagent.EXE`, modèle par défaut.

| Mesure | Un par un | Ensemble |
| --- | --- | --- |
| Durée totale | 6,7 s | **2,6 s** (2,6 fois plus vite) |
| Durée d'une réponse | 1,6 à 2,8 s | 2,3 à 2,6 s |
| Démarrage d'un agent | 0,48 à 0,53 s | 0,48 à 0,51 s |
| Mémoire vive par agent | 44 Mo (82 Mo pour le premier) | 44 Mo |

## Conséquences

- **Étape 02** : un démarrage d'une demi-seconde est acceptable. Pas besoin de garder des processus prêts d'avance.
- **Étape 04** : 3 agents au plus en même temps, comme décidé.

## Limites de cet essai

- Un seul passage, avec de petites questions sans outil. De vraies relectures enverront plus de texte : surveiller les refus `429`.
- 5 agents : non essayé, inutile tant que la limite est 3.

## Décisions

A1 à A5 ont été prises le même jour : voir le [README](../README.md).
