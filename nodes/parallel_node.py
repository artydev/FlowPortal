"""nodes/parallel_node.py — exécute plusieurs étapes indépendantes en même temps.

Step YAML:
    - id: collecte
      type: parallel
      max_workers: 3                # branches exécutées en même temps (défaut : toutes, 4 au plus)
      branches:
        paris: {type: http_get, url: "https://…"}
        lyon: {type: workflow, path: ville.yaml, inputs: {ville: lyon}}
    - id: suite
      type: log
      message: "{{collecte.paris.output}} / {{collecte.lyon.output}}"

Une branche `agent` a son propre CSAgent, lancé pour elle, en lecture seule, et arrêté dès qu'elle est finie
(agents_dedies.py) ; le CSAgent principal du portail ne sert pas.

Seuls les nœuds tournent dans des fils à part. La préparation des paramètres, les événements et l'affichage restent
dans le fil du moteur : l'interface et l'historique ne reçoivent jamais deux événements à la fois.
"""

import http.client
import queue
import threading
import time
from pathlib import Path

import console

from . import register

MAX_SIMULTANEES = 4     # branches en même temps quand `max_workers` est absent
MAX_AGENTS = 3          # agents en même temps, quel que soit `max_workers` (décision A3) : un processus et des appels au modèle chacun
# Un seul échange à la fois avec l'humain ou le CSAgent principal : interdits dans une branche.
TYPES_EXCLUSIFS = ("human_approval", "user_input", "route")
# Dans le sous-workflow qu'elle appelle, `agent` l'est aussi : il utiliserait le CSAgent principal (décision A5).
TYPES_EXCLUSIFS_SOUS_WORKFLOW = (*TYPES_EXCLUSIFS, "agent")
TYPES_INTERDITS = (*TYPES_EXCLUSIFS, "parallel", "end")
NOMS_RESERVES = ("output", "status", "returncode", "visits")      # champs de l'étape elle-même


def etapes_des_branches(step: dict) -> list:
    """Branches d'une étape parallel, sous forme d'étapes dont l'id est le nom de la branche ; [] pour un autre type."""
    branches = step.get("branches") if step.get("type") == "parallel" else None
    return [{**b, "id": nom} for nom, b in (branches.items() if isinstance(branches, dict) else ()) if isinstance(b, dict)]


class _Arret:
    """Demande d'arrêt vue par les branches : celle du workflow, ou celle de l'étape elle-même (voir parallel)."""

    def __init__(self, workflow):
        self._workflow, self._etape = workflow, threading.Event()

    def set(self) -> None:
        self._etape.set()

    def is_set(self) -> bool:
        return self._etape.is_set() or (self._workflow is not None and self._workflow.is_set())


def _executer(moteur, branche: dict, params: dict) -> dict:
    try:
        refus = moteur.refus_branche(branche)
        if refus:
            return {"output": refus, "status": "error"}
        if branche["type"] == "agent":
            return _executer_agent(moteur, branche, params)
        return moteur.executer(branche, params)
    except Exception as exc:                      # url invalide, délai dépassé… : les autres branches continuent
        return {"output": f"{type(exc).__name__} : {exc}", "status": "error"}


def _executer_agent(moteur, branche: dict, params: dict) -> dict:
    """Pose la question à un CSAgent neuf, en lecture seule. Il travaille dans le dossier courant, celui des chemins relatifs
    du workflow (app.py s'y place) ; csagent est aussi cherché parmi les fichiers livrés avec le programme."""
    from agents_dedies import AgentIndisponible, agent_dedie      # ici : ce module importe le paquet nodes
    arret = params["_cancel"]
    try:
        with agent_dedie(Path.cwd(), Path(__file__).resolve().parent.parent, lecture_seule=True, cancel=arret) as agent:
            try:
                # En lecture seule, CSAgent refuse au lieu de demander un accord. S'il en demandait un, personne ne le verrait.
                resultat = moteur.executer(branche, {**params, "csagent_url": agent.url, "csagent_key": agent.cle,
                                                     "_wait_approval": lambda: "rejected"})
            except (OSError, http.client.HTTPException) as exc:      # connexion coupée net : voir panne_en_cours
                resultat = {"output": f"{type(exc).__name__} : {exc}", "status": "error"}
            if resultat.get("status") == "error" and not arret.is_set():
                agent.echec = True                # son journal est gardé
                resultat["output"] = agent.panne_en_cours() or resultat["output"]
            return resultat
    except AgentIndisponible as exc:              # le message se suffit : il dit pourquoi et quoi faire
        return {"output": str(exc), "status": "error"}


def _resume(resultats: dict) -> str:
    """Sortie de l'étape : les branches en échec et leur raison, sinon la liste des branches."""
    echecs = [f"{nom} ({(str(r.get('output') or '').splitlines() or ['sans message'])[0][:200]})"
              for nom, r in resultats.items() if r.get("status") == "error"]
    total = len(resultats)
    if echecs:
        return f"{len(echecs)} branche{'s' * (len(echecs) > 1)} en échec sur {total} : {' ; '.join(echecs)}"
    return f"{total} branche{'s' * (total > 1)} terminée{'s' * (total > 1)} : {', '.join(resultats)}"


@register("parallel", summary="Exécute plusieurs étapes indépendantes en même temps ; sortie : un résultat par branche.", params={
    "branches":    ("étapes à exécuter en même temps : {nom: {type: …, paramètres de ce type}} ; le résultat d'une branche "
                    "se lit avec {{id.nom.output}}", True),
    "max_workers": ("nombre maximal de branches exécutées en même temps (entier ≥ 1 ; défaut : toutes, 4 au plus) ; "
                    "jamais plus de 3 agents à la fois", False),
})
def parallel(params: dict) -> dict:
    """
    Output fields:
        <branche>: résultat complet de la branche : {{collecte.paris.output}}, {{collecte.paris.status_code}}
        output:    résumé : les branches terminées, ou celles en échec avec leur raison
    Toutes les branches vont jusqu'au bout, même si l'une échoue ; l'étape est alors en erreur.
    """
    moteur, sid, branches = params["_engine"], params["_step_id"], params["branches"]
    arret = _Arret(params.get("_cancel"))
    moteur.annoncer_branches(sid, etapes_des_branches({"type": "parallel", "branches": branches}))
    a_faire, nouvelles = [], queue.SimpleQueue()
    verrou, agents = threading.Lock(), [0]        # verrou de a_faire et du nombre d'agents en cours

    def situer(branche_id: str):
        """Rappel d'une branche : confie ses événements au fil du moteur, au nom de la branche."""
        return lambda ev: nouvelles.put(("evenement", None, {**ev, "step_id": branche_id, "parent": sid}, 0))

    for nom, branche in branches.items():
        prets = {**moteur.parametres(branche, f"{sid}/{nom}"), "_cancel": arret,
                 "_emettre": lambda ev: nouvelles.put(("evenement", None, ev, 0))}      # sous-workflow
        if "_callback" in prets:                  # réflexions d'un agent ; sans interface, elles vont dans la console
            prets["_callback"] = situer(f"{sid}/{nom}")
        a_faire.append((nom, branche, prets))

    def prendre():
        """Prochaine branche à exécuter, ou None. Quand MAX_AGENTS agents travaillent, les branches `agent` sont passées : le fil
        qui finira l'un d'eux reviendra les prendre."""
        with verrou:
            for i, (_, branche, _) in enumerate(a_faire):
                if branche["type"] != "agent":
                    return a_faire.pop(i)
                if agents[0] < MAX_AGENTS:
                    agents[0] += 1
                    return a_faire.pop(i)
        return None

    def travailler():
        """Fil d'exécution : prend les branches une à une, et signale chaque début et chaque fin au moteur."""
        try:
            while not arret.is_set():
                suivante = prendre()
                if suivante is None:
                    return
                nom, branche, prets = suivante
                nouvelles.put(("debut", nom, None, 0))
                console.fil.branche = prets["_step_id"]
                t0 = time.time()
                resultat = _executer(moteur, branche, prets)
                if branche["type"] == "agent":
                    with verrou:
                        agents[0] -= 1
                nouvelles.put(("fin", nom, resultat, round(time.time() - t0, 1)))
        finally:
            nouvelles.put(("fil termine", None, None, 0))

    # Fils « daemon », et non ThreadPoolExecutor : fermer le portail n'attend pas la fin d'une branche.
    fils = [threading.Thread(target=travailler, daemon=True)
            for _ in range(min(len(branches), params.get("max_workers") or MAX_SIMULTANEES))]
    faits, actifs = {}, len(fils)
    try:
        for fil in fils:
            fil.start()
        while actifs:
            try:                                  # attente bornée : sous Windows, Ctrl+C n'interrompt pas une attente infinie
                quoi, nom, resultat, duree = nouvelles.get(timeout=0.2)
            except queue.Empty:
                continue
            if quoi == "fil termine":
                actifs -= 1
            elif quoi == "evenement":
                moteur.emettre(resultat)
            elif quoi == "debut":
                moteur.annoncer_debut(f"{sid}/{nom}", branches[nom]["type"], parent=sid)
            else:
                faits[nom] = resultat
                if resultat.get("status") != "error" or not arret.is_set():      # interrompue : ce n'est pas un échec
                    moteur.annoncer(f"{sid}/{nom}", resultat, duree, parent=sid)
    finally:                                      # Ctrl+C ou erreur : les scripts en cours sont arrêtés avant de sortir
        arret.set()
        for fil in fils:
            if fil.ident:
                fil.join(timeout=2)

    interrompue = {"output": "Arrêté par l'utilisateur", "status": "error"}
    resultats = {nom: faits.get(nom, interrompue) for nom in branches}
    return {**resultats, "output": _resume(resultats),
            "status": "error" if any(r.get("status") == "error" for r in resultats.values()) else "ok"}
