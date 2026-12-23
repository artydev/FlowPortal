"""Essaie un CSAgent dédié sur ce PC, avec le vrai CSAgent et le vrai modèle : usage normal, arrêt, plantage.

    py agents-paralleles/02-agent-dedie/essai_agent_dedie.py

FlowPortal peut rester ouvert : l'essai travaille dans un dossier temporaire. Une seule question est posée au modèle.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE))
os.environ["NO_PROXY"] = ",".join(x for x in (os.environ.get("NO_PROXY"), "localhost", "127.0.0.1") if x)

import agents_dedies as ad  # noqa: E402
import csagent_worker as cw  # noqa: E402
from nodes import REGISTRY  # noqa: E402


def restes(dossier: Path) -> list:
    return sorted(p.name for p in (dossier / "tmp" / "agents").glob("*"))


def usage_normal(dossier: Path, commande: list) -> tuple:
    debut = time.monotonic()
    with ad.agent_dedie(dossier, command=commande) as agent:
        demarrage = time.monotonic() - debut
        r = REGISTRY["agent"]({"prompt": "Sans utiliser d'outil, réponds seulement : OK", "csagent_url": agent.url,
                               "csagent_key": agent.cle, "timeout": 120, "_callback": lambda ev: None})
        fin = time.monotonic()
    arret = time.monotonic() - fin
    bon = r.get("status") == "ok" and ad.naissance(agent.proc.pid) is None and not restes(dossier)
    return bon, f"démarré en {demarrage:.2f} s, arrêté en {arret:.2f} s, réponse : {str(r.get('output')).strip()[:200]}"


def arret_au_demarrage(dossier: Path, commande: list) -> tuple:
    cancel = threading.Event()
    threading.Timer(0.1, cancel.set).start()
    debut = time.monotonic()
    try:
        with ad.agent_dedie(dossier, command=commande, cancel=cancel):
            return False, "l'agent a répondu avant l'arrêt : relancer l'essai"
    except ad.AgentArrete:
        duree = time.monotonic() - debut
    return duree < 3 and not restes(dossier), f"tout est fini en {duree:.2f} s"


def plantage(dossier: Path, commande: list) -> tuple:
    vu = subprocess.run([sys.executable, __file__, "--planter", str(dossier), *commande], capture_output=True,
                        encoding="utf-8", errors="replace")
    if not vu.stdout.strip().isdigit():
        return False, f"l'agent n'a pas démarré : {vu.stderr.strip()[-400:]}"
    pid = int(vu.stdout)
    if not ad.naissance(pid):
        return False, "l'agent s'est arrêté avec le plantage : rien à vérifier"
    arretes = ad.nettoyer(dossier)
    return arretes == [pid] and ad.naissance(pid) is None, f"agent {pid} laissé par le plantage, puis arrêté : {arretes == [pid]}"


def planter(dossier: str, commande: list) -> None:
    with ad.agent_dedie(dossier, command=commande) as agent:
        print(agent.proc.pid, flush=True)
        os._exit(1)


def main() -> int:
    commande = cw.find_binary(RACINE)
    if not commande:
        print("CSAgent est introuvable : placez-le à côté de FlowPortal, dans le PATH, ou indiquez CSAGENT_BIN.")
        return 2
    dossier, tout = Path(tempfile.mkdtemp(prefix="essai-agent-")), True
    try:
        for nom, essai in (("Usage normal", usage_normal), ("Arrêt au démarrage", arret_au_demarrage), ("Plantage", plantage)):
            try:
                bon, detail = essai(dossier, commande)
            except ad.AgentIndisponible as exc:
                bon, detail = False, str(exc)
            tout = tout and bon
            print(f"{'OK   ' if bon else 'ÉCHEC'} {nom} : {detail}", flush=True)
    finally:
        ad.fermer()
        shutil.rmtree(dossier, ignore_errors=True)
    print("Tout est bon." if tout else "Copiez ces lignes dans la discussion.")
    return 0 if tout else 1


if __name__ == "__main__":
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    if sys.argv[1:2] == ["--planter"]:
        planter(sys.argv[2], sys.argv[3:])
    sys.exit(main())
