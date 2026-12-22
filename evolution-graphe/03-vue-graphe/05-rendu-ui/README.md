# 03.05 · Onglet Graphe dans ui/portal.html

Étape : [03 · Vue graphe dans le portail](../README.md) · statut : fait

## Objectif

Afficher le graphe dans le panneau d'un workflow, surligner l'étape en cours et rejouer le chemin d'un lancement passé.

## Travail

1. Ajouter une route qui sert `Portal.graph(nom)` en JSON (même mécanisme que les autres appels du portail).
2. Ajouter l'onglet **Graphe** (id `tab-graphe`) à côté de YAML et Résultat.
3. Dessiner en SVG écrit à la main (disposition en couches de haut en bas) ou avec une bibliothèque embarquée hors ligne : décision d'équipe.
4. Pendant un lancement : surligner le nœud reçu dans `step_start`, griser les étapes sautées.
5. Dans l'historique : surligner les arêtes de `path` (04).

## Tests intermédiaires

Fichier : [`test_03_05_rendu_ui.py`](test_03_05_rendu_ui.py) (2 tests).

| Test | Vérifie |
| --- | --- |
| `RenduUI.test_onglet_present` | ui/portal.html contient l'onglet Graphe |
| `RenduUI.test_pas_de_ressource_externe` | aucun script ou style chargé depuis Internet |

Lancer uniquement cette sous-étape :

```
python evolution-graphe/lancer_tests.py 03-vue-graphe/05-rendu-ui
```

## Vérification manuelle

- [x] `demo_routing.yaml` : les trois branches de `next_if` apparaissent avec leur libellé
- [x] `demo_autofix.yaml` réécrit (étape 01) : le cycle est mis en évidence avec « max 3 »
- [x] un lancement en cours surligne l'étape active en temps réel
- [x] un lancement passé montre le chemin parcouru
- [x] lisible en thème clair et sombre, et à 720 px de large

## Fini quand

- [x] vérification manuelle faite
- [ ] fonctionne sans accès réseau (exe compilé) : aucune requête externe depuis les sources, exécutable à vérifier

## Réalisation (2026-12-22)

- Route `portal_graph` dans `app.py`, onglet dans le panneau et dans le résultat d'un lancement.
- `ui/graph-layout.js` calcule les positions, sans DOM : c'est le seul fichier à remplacer pour passer à dagre.
  `ui/graph-view.js` dessine.
- Les flèches ne passent jamais sur une étape ; les retours de boucle contournent par la droite.
- Chaque état a une couleur et un pictogramme ; la liste des étapes reste disponible dans l'onglet voisin.
- Vérification manuelle faite dans Chromium, sur les sources. L'exécutable compilé n'a pas été construit.
