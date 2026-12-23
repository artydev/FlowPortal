"""
agents_dedies.py — un CSAgent neuf pour une seule tâche, arrêté dès qu'elle est finie.

    with agent_dedie(APP_DIR) as agent:
        REGISTRY["agent"]({"prompt": "…", "csagent_url": agent.url, "csagent_key": agent.cle})

Chaque agent a son processus, son port, sa clé et sa mémoire : rien n'est partagé avec le CSAgent principal du portail
(csagent_worker.py) ni avec un autre agent. Il travaille dans le dossier de FlowPortal, comme le principal.

Avec lecture_seule=True, CSAgent lui-même bloque tout outil qui modifie quelque chose (`--read-only`, CSAgent 0.9.24).

Dans tmp/agents/, pour un agent « agent_AAAAMMJJ-HHMMSS_xxxxxxxx » :
    <nom>/       sa mémoire, effacée à la fin
    <nom>.log    son journal, gardé seulement après un échec (les plus anciens sont supprimés)
    <nom>.json   sa fiche : quel processus, lancé par quel FlowPortal. Elle existe tant qu'il reste quelque chose à
                 arrêter ou à effacer : après un plantage, nettoyer() s'en sert.
"""
from __future__ import annotations

import atexit
import ctypes
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import csagent_worker as cw
from sauvegarde import _insister

GARDER_JOURNAUX = 10            # journaux d'échec gardés dans tmp/agents/
DELAI_EFFACEMENT = 2.0          # secondes : sous Windows, un fichier peut rester occupé juste après l'arrêt

DELAI_AIDE = 15.0               # secondes accordées à `csagent --help`

_actifs: dict = {}              # nom → Agent lancé par ce FlowPortal
_verrou = threading.RLock()     # réentrant : fermer() peut interrompre, par un signal, le fil qui le tient déjà
_ferme = False
_verrou_aide = threading.Lock()     # trois agents lancés ensemble ne vérifient qu'une fois le même programme
_sait_lire_seulement: set = set()   # programmes déjà vérifiés, voir exiger_lecture_seule()


class AgentIndisponible(RuntimeError):
    """L'agent n'a pas pu démarrer ; le message dit pourquoi et quoi faire."""


class AgentArrete(AgentIndisponible):
    """L'utilisateur a demandé l'arrêt pendant le démarrage."""


# ── identité d'un processus ───────────────────────────────────────────────────
def _naissance_windows(pid: int) -> str | None:
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    k32.GetProcessTimes.argtypes = (wintypes.HANDLE, *[ctypes.POINTER(wintypes.FILETIME)] * 4)
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = k32.OpenProcess(0x1000, False, pid)                   # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None if ctypes.get_last_error() == 87 else ""       # ERROR_INVALID_PARAMETER : ce numéro n'existe pas
    try:
        code, temps = wintypes.DWORD(), [wintypes.FILETIME() for _ in range(4)]
        if k32.GetExitCodeProcess(handle, ctypes.byref(code)) and code.value != 259:      # STILL_ACTIVE
            return None
        if not k32.GetProcessTimes(handle, *map(ctypes.byref, temps)):
            return ""
        return str(temps[0].dwHighDateTime << 32 | temps[0].dwLowDateTime)
    finally:
        k32.CloseHandle(handle)


def naissance(pid: int) -> str | None:
    """Instant de création du processus : avec son numéro, il l'identifie sans erreur, même si le système a réutilisé
    ce numéro. None : le processus n'existe pas ou plus ; '' : impossible à savoir."""
    if cw._IS_WINDOWS:
        return _naissance_windows(pid)
    if Path("/proc/self/stat").exists():
        try:
            champs = Path(f"/proc/{pid}/stat").read_text(errors="replace").rpartition(")")[2].split()
        except (FileNotFoundError, ProcessLookupError):
            return None
        except OSError:
            return ""
        return None if champs[0] in "ZX" else champs[19]           # Z : terminé, pas encore relevé par son parent
    vu = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True,     # macOS
                        env={**os.environ, "LC_ALL": "C", "TZ": "UTC"})
    return vu.stdout.strip() or None


# ── lecture seule ─────────────────────────────────────────────────────────────
def exiger_lecture_seule(commande: list) -> None:
    """Lève AgentIndisponible si ce CSAgent ne connaît pas --read-only : il ignorerait l'option sans le dire, et l'agent
    pourrait tout modifier. Vérifié une seule fois par programme, et de nouveau s'il a été remplacé."""
    def version(partie):
        try:
            infos = os.stat(partie)
            return partie, infos.st_mtime_ns, infos.st_size
        except OSError:
            return partie
    cle = tuple(version(str(partie)) for partie in commande)
    with _verrou_aide:
        if cle not in _sait_lire_seulement:
            _verifier_lecture_seule(commande)
            _sait_lire_seulement.add(cle)


def _verifier_lecture_seule(commande: list) -> None:
    try:
        vu = subprocess.run([*commande, "--help"], stdin=subprocess.DEVNULL, capture_output=True, timeout=DELAI_AIDE,
                            encoding="utf-8", errors="replace", creationflags=0x08000000 if cw._IS_WINDOWS else 0)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise AgentIndisponible(f"CSAgent n'a pas pu être vérifié avant de lancer un agent en lecture seule : {exc}") from exc
    if "--read-only" not in vu.stdout:
        raise AgentIndisponible("CSAgent est trop ancien pour un agent en lecture seule : installez la version 0.9.24 ou une "
                                f"plus récente.\nProgramme utilisé : {' '.join(map(str, commande))}")


# ── un agent ──────────────────────────────────────────────────────────────────
def _effacer(chemin: Path) -> bool:
    """Efface un fichier ou un dossier. Rend False s'il est encore là."""
    try:
        if chemin.is_dir():
            _insister(lambda: shutil.rmtree(chemin), DELAI_EFFACEMENT)
        else:
            _insister(lambda: chemin.unlink(missing_ok=True), DELAI_EFFACEMENT)
    except OSError:
        pass
    return not chemin.exists()


class Agent:
    """Un CSAgent dédié. L'appelant utilise `url` et `cle`, et met `echec` à True pour garder le journal."""

    def __init__(self, app_dir: Path):
        self.nom = f"agent_{datetime.now():%Y%m%d-%H%M%S}_{secrets.token_hex(4)}"
        self.app_dir, self.dossier = Path(app_dir), Path(app_dir) / "tmp" / "agents"
        self.memoire = self.dossier / self.nom
        self.journal = self.dossier / f"{self.nom}.log"
        self.fiche = self.dossier / f"{self.nom}.json"
        self.port, self.url, self.cle = 0, "", secrets.token_hex(24)
        self.proc: subprocess.Popen | None = None
        self.echec = False

    def lancer(self, commande: list, options) -> None:
        with _verrou:                             # fermer() voit donc tout agent lancé, et aucun ne part après lui
            if _ferme:
                raise AgentArrete("FlowPortal se ferme : aucun agent n'est lancé.")
            pris = {a.port for a in _actifs.values()}
            while not self.port or self.port in pris:      # deux agents lancés ensemble peuvent recevoir le même port
                self.port = cw.free_port()
            self.url = f"http://localhost:{self.port}"
            self.dossier.mkdir(parents=True, exist_ok=True)
            memoire = str(self.memoire.relative_to(self.app_dir))
            self.proc = cw.launch([*cw.agent_args(commande, self.port, self.cle, memoire), *options],
                                  self.app_dir, self.journal)
            _actifs[self.nom] = self
            fiche = {"pid": self.proc.pid, "naissance": naissance(self.proc.pid),
                     "portail": os.getpid(), "portail_naissance": naissance(os.getpid())}
            provisoire = self.fiche.with_suffix(".tmp")    # une autre fenêtre ne lit jamais une fiche à moitié écrite
            provisoire.write_text(json.dumps(fiche), encoding="utf-8")
            os.replace(provisoire, self.fiche)

    def attendre(self, cancel) -> None:
        """Rend la main quand CSAgent répond ; sinon lève AgentIndisponible, ou AgentArrete sur demande d'arrêt."""
        delai = cw.start_timeout()
        fin = time.monotonic() + delai
        while True:
            if _ferme or (cancel is not None and cancel.is_set()):
                raise AgentArrete("Arrêté par l'utilisateur")
            repond = cw.port_open(self.url, 0.3)
            if self.proc.poll() is not None:
                raise self._panne(f"CSAgent s'est arrêté au démarrage (code {self.proc.returncode}).")
            if repond:
                return
            if time.monotonic() > fin:
                raise self._panne(f"CSAgent ne répond pas après {delai:g} s.")
            time.sleep(0.05)

    def _panne(self, raison: str) -> AgentIndisponible:
        return AgentIndisponible(f"{raison}{cw.log_tail(self.journal)}\nJournal complet : {self.journal}")

    def panne_en_cours(self) -> str | None:
        """Message si CSAgent s'est arrêté tout seul pendant la question, sinon None. À demander après une réponse en erreur :
        la connexion se coupe un peu avant la fin du processus, d'où la courte attente."""
        try:
            code = self.proc.wait(0.3)
        except subprocess.TimeoutExpired:
            return None
        return str(self._panne(f"CSAgent s'est arrêté pendant la question (code {code})."))

    def arreter(self) -> None:
        """Arrête le processus et ses enfants, puis efface ses fichiers. Sans effet la deuxième fois.

        De force tout de suite : sa mémoire est jetée, il n'a rien à enregistrer. Si quelque chose résiste, la fiche
        reste et nettoyer() réessaiera au prochain démarrage de FlowPortal."""
        if self.proc is not None:
            seul = not _ferme and self.nom in _actifs and self.proc.poll() is not None      # mort sans qu'on l'arrête
            self.echec = self.echec or seul
            if not cw.stop_process(self.proc, 0):
                print(f"CSAgent (pid {self.proc.pid}) ne s'arrête pas : fermez-le à la main.", file=sys.stderr, flush=True)
                return
        with _verrou:
            _actifs.pop(self.nom, None)
        if _effacer(self.memoire):
            _effacer(self.fiche)
        if self.echec:
            _purger_journaux(self.dossier)
        else:
            _effacer(self.journal)


@contextmanager
def agent_dedie(app_dir, res_dir=None, *, lecture_seule=False, options=(), cancel=None, command=None):
    """Démarre un CSAgent neuf, le rend quand il répond, et l'arrête à la sortie du bloc, quoi qu'il arrive.

    lecture_seule : l'agent ne peut rien modifier ; refusé si CSAgent est trop ancien pour le garantir.
    options : options de CSAgent en plus ; cancel : événement d'arrêt du workflow, surveillé pendant le démarrage ;
    command : commande de CSAgent (tests), sinon la même recherche que pour le CSAgent principal. CSAGENT_URL ne compte
    pas : elle désigne le CSAgent principal, un agent dédié est toujours lancé ici."""
    commande = command or cw.find_binary(Path(app_dir), Path(res_dir) if res_dir else None)
    if not commande:
        raise AgentIndisponible("CSAgent est introuvable : placez csagent à côté de FlowPortal, ajoutez-le au PATH ou "
                                "indiquez son chemin avec la variable CSAGENT_BIN.")
    if lecture_seule:
        exiger_lecture_seule(commande)
        options = [*options, "--read-only"]
    agent = Agent(app_dir)
    try:
        try:
            agent.lancer(commande, options)
        except OSError as exc:
            raise AgentIndisponible(f"CSAgent n'a pas pu être lancé : {exc}") from exc
        agent.attendre(cancel)
        yield agent
    except AgentArrete:
        raise
    except Exception:
        agent.echec = agent.proc is not None      # jamais lancé : son journal est vide
        raise
    finally:
        agent.arreter()


# ── fermeture, restes d'un plantage ───────────────────────────────────────────
def fermer() -> None:
    """FlowPortal se ferme : arrête tous ses agents dédiés et n'en laisse plus partir."""
    global _ferme
    _ferme = True
    with _verrou:
        agents = list(_actifs.values())
    for agent in agents:
        agent.arreter()


atexit.register(fermer)


def _purger_journaux(dossier: Path) -> None:
    """Ne garde que les derniers journaux d'échec ; celui d'un agent qui a encore sa fiche n'est jamais touché."""
    finis = sorted(j for j in dossier.glob("agent_*.log") if not j.with_suffix(".json").exists())
    for journal in finis[:-GARDER_JOURNAUX]:
        _effacer(journal)


def nettoyer(app_dir) -> list[int]:
    """Arrête les agents qu'un FlowPortal disparu a laissés et efface leur mémoire ; leur journal est gardé.

    Dans le doute, ne touche à rien : ni aux agents d'un FlowPortal qui tourne encore (une autre fenêtre), ni à un
    processus qui aurait repris le numéro d'un ancien agent. Rend les numéros des processus arrêtés."""
    dossier, arretes = Path(app_dir) / "tmp" / "agents", []
    for fiche in sorted(dossier.glob("agent_*.json")):
        try:
            infos = json.loads(fiche.read_text(encoding="utf-8"))
            pid, ne = int(infos["pid"]), infos["naissance"]
            portail, portail_ne = int(infos["portail"]), infos["portail_naissance"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        vu = naissance(portail)
        if vu is not None and (not vu or not portail_ne or vu == portail_ne):      # il tourne, ou on ne sait pas
            continue
        vu = naissance(pid)
        if vu == "" or (vu and ne == ""):         # impossible de dire si c'est lui
            continue
        if vu and vu == ne:
            cw._kill_tree(pid, force=True)
            fin = time.monotonic() + 3
            while naissance(pid) == ne and time.monotonic() < fin:
                time.sleep(0.05)
            if naissance(pid) == ne:
                continue
            arretes.append(pid)
        if _effacer(fiche.with_suffix("")):
            _effacer(fiche)
    _purger_journaux(dossier)
    return arretes
