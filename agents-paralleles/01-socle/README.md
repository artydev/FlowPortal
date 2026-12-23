# 01 · Socle : longues instructions, longs lancements

Phase 1 · statut : fait ([rapport](RAPPORT.md)) · dépend de : rien

## Objectif

Corriger deux limites qui existent déjà, et que des agents en parallèle rendraient fréquentes.

## Fichiers touchés

`nodes/agent_node.py`, `app.py`, le faux CSAgent de `evolution-graphe/_commun.py`

## Sous-étapes

### 01.01 · Envoyer l'instruction en POST

Aujourd'hui, `GET /api/chat?prompt=…` : au-delà de 8 000 caractères encodés environ, CSAgent répond 414. Il accepte déjà un formulaire
`multipart/form-data` en POST, sans changement de son côté.

| Test prévu | Vérifie |
| --- | --- |
| instruction longue | 50 000 caractères accentués arrivent entiers |
| non-régression | réflexions, accords, arrêt et `output_schema` fonctionnent comme avant |

### 01.02 · Une limite de 10 minutes qui arrête vraiment

`_watchdog()` dans `app.py` déclare une erreur au bout de `DUREE_MAX` sans arrêter le moteur. Proposition : ne plus limiter la durée
totale, car **Arrêter** existe et chaque étape a son délai ; garder les 10 minutes pour l'attente d'une réponse humaine.

| Test prévu | Vérifie |
| --- | --- |
| lancement long | il va au bout et finit « ok » |
| un seul lancement | tant que le moteur tourne, un second est refusé |
| réponse humaine | sans réponse, le lancement est mis de côté comme aujourd'hui |

## Réalisation

- 01.01 : `_requete()` dans `nodes/agent_node.py` ; tests dans `tests/test_instructions_longues.py`.
- 01.02 : `_watchdog()` supprimé de `app.py` ; tests dans `tests/test_lancements_longs.py`. En plus du plan : l'interface
  classique refuse elle aussi un second lancement, et une réponse tardive à une demande d'accord de l'agent n'échoue plus.

## Fini quand

- [x] les tests des deux sous-étapes sont verts
- [x] un vrai workflow avec agent tourne comme avant (sur le PC, avec le vrai modèle) : confirmé par Artydev le 2026-12-23
