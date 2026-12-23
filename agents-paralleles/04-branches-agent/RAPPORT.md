# Rapport · Étape 04 · Des agents dans une étape `parallel`

Date : 2026-12-23 · Statut : **codé et testé**, essayé deux fois sur le PC · Branche : `claude/project-thread-mftt2e`, vers
`evolution-agents`

## En bref

`type: agent` est maintenant permis dans une branche `parallel`. Chaque agent a son propre CSAgent, en lecture seule, arrêté dès qu'il a
répondu. Avec le vrai CSAgent 0.9.24 et un faux modèle, trois agents répondent en 3,1 s ensemble, contre 9,9 s l'un après l'autre (mesurées sous Linux avec
`diagnostic_durees.py`).

```yaml
- id: revue
  type: parallel
  branches:
    securite: {type: agent, prompt: "Relis {{fichier}} : failles de sécurité."}
    lenteurs: {type: agent, prompt: "Relis {{fichier}} : lenteurs."}
- id: synthese
  type: agent
  prompt: "Réunis ces deux avis : {{revue.securite.output}} {{revue.lenteurs.output}}"
```

## Ce qui a été fait

| Sous-étape | Résultat |
| --- | --- |
| 04.01 Exécuter | un CSAgent neuf par branche ; l'étape suivante lit toutes les réponses |
| 04.02 Réponses structurées | `output_schema` marche dans une branche ; la relance se fait avec le même agent |
| 04.03 Trois agents au plus (A3) | un plafond, même si `max_workers` est plus grand ; les branches sans agent n'attendent pas |
| 04.04 Échec (A4) | les autres agents finissent, l'étape est en erreur ; avec `continue_on_error`, la synthèse sait quel avis manque |
| 04.05 Arrêter | tous les agents sont arrêtés, ceux qui attendaient ne démarrent pas |
| 04.06 Contrôle | `--check` refuse `csagent_url` et `csagent_key` dans une branche, `route` et les sous-workflows avec agent (A5) ; il avertit pour une boucle sans `max_visits`, un `max_workers` trop grand ou un `auto_confirm` inutile |

## Deux changements en plus

1. **Une réponse coupée est maintenant une erreur, y compris pour une étape `agent` ordinaire.** Avant, si CSAgent s'arrêtait en pleine
   réponse, l'étape était « réussie » avec un texte incomplet ou vide. CSAgent annonce toujours la fin de sa réponse : on s'y fie.
2. **Reprendre** refait sans demander d'accord une étape `parallel` interrompue dont les branches ne font que lire, agents compris.

## Vérifications

| Contrôle | Résultat |
| --- | --- |
| Suite Python | **732** tests, 1 ignoré (710 avant, 22 ajoutés) |
| Tests JavaScript, étape 08 de `evolution-graphe` | tous réussis |
| `engine.py --check` sur les workflows et modèles | aucune erreur |
| CSAgent 0.9.24 compilé (Linux) et faux modèle | trois agents lisent chacun leur fichier, la synthèse réunit les trois ; **Arrêter** : 0,2 s, aucun processus restant |

Un test existant, `test_un_ancien_worker_est_arrete_au_demarrage`, a échoué une fois quand plusieurs fichiers de tests tournaient en même
temps. Il a réussi seul trois fois de suite, puis dans la dernière suite complète. Cette étape ne touche pas au code qu'il vérifie.

Suite complète sur le PC (Windows, 2026-12-23) : 731 réussis ou ignorés sur 732, un échec, `test_agent_qui_meurt_ou_coupe`. Le faux CSAgent
des tests écrivait ses accents dans l'encodage de Windows ; il écrit maintenant en UTF-8, comme le vrai. Le programme n'est pas en cause : `CsAgent.exe` 0.9.24,
lancé sous Wine avec sa sortie dans un fichier, écrit bien ses accents en UTF-8.

## À savoir

1. **Le portail ne montre pas encore les réflexions de chaque agent**, seulement le début, la fin et la réponse. C'est l'étape 05. Dans
   un terminal, chaque ligne dit déjà de quelle branche elle vient.
2. Un agent de branche ne connaît que son instruction : ni la conversation du portail, ni les autres branches.
3. **Non essayé** : l'exécutable compilé.

## Essai sur le PC

```
cd c:\temp\FlowPortal
git fetch
git switch claude/project-thread-mftt2e
py agents-paralleles/04-branches-agent/essai_branches_agent.py
```

L'essai pose environ sept questions au modèle et n'écrit que dans un dossier temporaire. Il doit afficher deux lignes `OK`, puis « Tout est bon. ».

**Résultat, 2026-12-23** (Windows, vrai modèle, CSAgent 0.9.24) : 2/2 `OK`, « Tout est bon. ». Les trois codes ont été trouvés et réunis ;
**Arrêter** a pris 1,0 s, sans processus restant.

### Une lenteur passagère, non expliquée

| Essai, à une minute d'écart environ | Durée de l'étape, trois agents ensemble |
| --- | --- |
| premier | **36,0 s** |
| second | **4,3 s** |

L'essai affichait aussi « 107,9 s » puis « 12,8 s l'un après l'autre » : c'était la **somme** des durées des trois agents, pas une mesure.
Le gain sur ce PC n'est donc pas mesuré à cette étape, et l'essai n'affiche plus cette somme.

Rien dans FlowPortal n'explique 30 s de plus au premier lancement : la vérification de `--read-only` est abandonnée après 15 s, et ce
même CSAgent venait déjà de démarrer pour la synthèse. CSAgent n'a pas non plus d'attente fixe de cette durée. Reste le fournisseur du
modèle, **sans preuve** : réponse lente, ou refus (429), après lequel CSAgent attend jusqu'à 70 s et réessaie sans le dire.

Si cela revient, ce diagnostic mesure chaque phase, l'un après l'autre puis ensemble, et affiche les refus :

```
py agents-paralleles/04-branches-agent/diagnostic_durees.py
```

## Suite

Étape 05 : suivi de chaque agent dans le portail, et un exemple complet.
