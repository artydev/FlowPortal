# 00 · Essai sur le PC et décisions

Phase 0 · statut : fait ([rapport](RAPPORT.md)) · dépend de : rien

## Objectif

Savoir combien d'agents le PC et surtout le **fournisseur du modèle** acceptent en même temps. L'étude n'a pas pu le mesurer : elle
utilisait un faux modèle, sous Linux.

## Sous-étapes

### 00.01 · Lancer l'essai

FlowPortal n'a pas besoin d'être ouvert. Dans la fenêtre où `ALBERT_API_KEY` est définie :

```
cd c:\temp\FlowPortal
py agents-paralleles\00-essai-pc\essai_agents.py
```

Il pose trois petites questions l'une après l'autre, puis trois en même temps. Coût estimé : 40 000 jetons au total. Le bilan
s'affiche et s'écrit dans `tmp\essai-agents.md`.

Si tout va bien, recommencer avec 5 agents : `py agents-paralleles\00-essai-pc\essai_agents.py 5`.

| Ce que l'on lit | Ce que l'on en conclut |
| --- | --- |
| « En même temps » bien plus court que « L'un après l'autre » | le parallélisme est utile : on continue |
| Durées proches | le fournisseur traite les demandes une par une : le projet n'apporte presque rien |
| Alertes `429` ou « rate limit » | trop de demandes à la fois : baisser le nombre d'agents (A3) |
| Démarrage de plusieurs secondes | garder des processus prêts d'avance (étape 02) |

### 00.02 · Prendre les décisions

Fait le 2026-12-23 : voir A1 à A5 dans le [README](../README.md). A3 (3 agents) est à revoir si l'essai montre des refus `429`.

## Fini quand

- [x] le bilan avec 3 agents est connu : 2,6 fois plus vite ensemble
- [x] A1 à A5 sont décidées
