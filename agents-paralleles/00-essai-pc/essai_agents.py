"""Mesure plusieurs CSAgent lancés en même temps sur ce PC, avec le vrai modèle.

    py agents-paralleles/00-essai-pc/essai_agents.py            # 3 agents
    py agents-paralleles/00-essai-pc/essai_agents.py 5          # 5 agents

FlowPortal n'a pas besoin d'être ouvert. Il faut ALBERT_API_KEY (ou CSAGENT_ENDPOINT) comme pour CSAgent.
Le script pose N petites questions l'une après l'autre, puis les mêmes en même temps : 2 × N questions en tout.
Chaque agent a son propre processus, son port et sa mémoire, dans un dossier temporaire effacé à la fin.
Le bilan s'affiche et s'écrit dans tmp/essai-agents.md.
"""

import os
import platform
import re
import secrets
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

import csagent_worker as cw  # noqa: E402
from nodes import REGISTRY  # noqa: E402

SUJETS = ["la sécurité", "la performance", "la lisibilité", "les tests", "la documentation", "l'accessibilité"]
DEMARRAGE_MAX = 45          # secondes


class Agent:
    """Un CSAgent à part : processus, port, clé et mémoire à lui."""

    def __init__(self, commande: list, dossier: Path, nom: str):
        self.nom, self.cle = nom, secrets.token_hex(16)
        port = cw.free_port()
        self.url = f"http://localhost:{port}"
        args = [*commande, "--api", "--yes", "--port", str(port), "--api-key", self.cle,
                "--no-route", "--mem", nom, "--no-distill"]
        if os.environ.get("CSAGENT_MODEL", "").strip():
            args += ["--model", os.environ["CSAGENT_MODEL"].strip()]
        options = {"creationflags": 0x08000000 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
        self.journal = dossier / f"{nom}.log"
        debut = time.monotonic()
        with open(self.journal, "wb") as log:
            self.proc = subprocess.Popen(args, cwd=dossier, stdin=subprocess.DEVNULL, stdout=log,
                                         stderr=subprocess.STDOUT, **options)
        while not cw.port_open(self.url, 0.3):
            if self.proc.poll() is not None or time.monotonic() - debut > DEMARRAGE_MAX:
                self.arreter()
                raise RuntimeError(f"CSAgent n'a pas démarré :\n{self.journal.read_text('utf-8', 'replace')[-800:]}")
            time.sleep(0.02)
        self.demarrage = time.monotonic() - debut

    def demander(self, sujet: str) -> dict:
        """Pose une question avec le client de FlowPortal. Rend {ok, duree, texte, alertes}."""
        code, alertes = secrets.token_hex(3).upper(), []
        debut = time.monotonic()
        try:
            r = REGISTRY["agent"]({
                "prompt": f"Sans utiliser d'outil, donne en trois phrases un conseil sur {sujet} d'un programme Python. "
                          f"Termine par le code {code}.",
                "csagent_url": self.url, "csagent_key": self.cle, "timeout": 180,
                "_callback": lambda ev: alertes.append(str(ev.get("data"))) if ev.get("type") == "agent_warning" else None})
        except Exception as exc:                  # une connexion perdue ne doit pas arrêter la mesure
            r = {"status": "error", "output": f"{type(exc).__name__} : {exc}"}
        texte = str(r.get("output"))
        return {"ok": r.get("status") == "ok" and code in texte, "duree": time.monotonic() - debut, "texte": texte,
                "alertes": alertes}

    def memoire(self) -> str:
        """Mémoire vive utilisée, telle que le système l'affiche."""
        try:
            if os.name == "nt":
                ligne = cw._process_text(self.proc.pid).strip()
                return ligne.rsplit('","', 1)[-1].strip('"').replace("\u00ff", " ") or "?"      # espace insécable mal décodée
            texte = Path(f"/proc/{self.proc.pid}/status").read_text()
            return f"{int(re.search(r'VmRSS:\s+(\d+)', texte)[1]) // 1024} Mo"
        except (OSError, ValueError, TypeError):
            return "?"

    def arreter(self) -> None:
        if self.proc.poll() is None:
            cw._kill_tree(self.proc.pid, force=True)
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                print(f"  ⚠  CSAgent {self.nom} (pid {self.proc.pid}) ne s'arrête pas, fermez-le à la main")


def serie(commande: list, dossier: Path, nombre: int, ensemble: bool) -> dict:
    """Lance `nombre` agents neufs et les interroge, ensemble ou l'un après l'autre."""
    agents, reponses = [], [None] * nombre

    def demander(i):
        reponses[i] = agents[i].demander(SUJETS[i % len(SUJETS)])

    try:
        for i in range(nombre):
            agents.append(Agent(commande, dossier, f"{'ensemble' if ensemble else 'suite'}{i + 1}"))
        debut = time.monotonic()
        if ensemble:
            fils = [threading.Thread(target=demander, args=(i,)) for i in range(nombre)]
            for f in fils:
                f.start()
            for f in fils:
                f.join()
        else:
            for i in range(nombre):
                demander(i)
        return {"duree": time.monotonic() - debut, "reponses": reponses,
                "demarrages": [a.demarrage for a in agents], "memoires": [a.memoire() for a in agents]}
    finally:
        for a in agents:
            a.arreter()


def bilan(suite: dict, ensemble: dict, commande: list) -> str:
    def lignes(nom, s):
        for i, r in enumerate(s["reponses"], 1):
            detail = " ; ".join(r["alertes"]) or ("" if r["ok"] else r["texte"])
            yield (f"| {nom} {i} | {'oui' if r['ok'] else 'NON'} | {r['duree']:.1f} s | {s['demarrages'][i - 1]:.2f} s | "
                   f"{s['memoires'][i - 1]} | {' '.join(detail.split())[:200].replace('|', '/')} |")

    tous = suite["reponses"] + ensemble["reponses"]
    return "\n".join([
        "# Essai : plusieurs CSAgent en même temps", "",
        f"- Système : {platform.system()} {platform.release()}, {os.cpu_count()} processeurs logiques",
        f"- CSAgent : {Path(commande[0]).name}, modèle : {os.environ.get('CSAGENT_MODEL') or 'par défaut'}",
        f"- L'un après l'autre : **{suite['duree']:.1f} s**",
        f"- En même temps : **{ensemble['duree']:.1f} s** ({suite['duree'] / max(ensemble['duree'], 0.01):.1f} fois plus vite)",
        f"- Réponses correctes : {sum(r['ok'] for r in tous)} sur {len(tous)}", "",
        "| Agent | Réponse correcte | Durée | Démarrage | Mémoire vive | Alertes ou erreur |", "| --- | --- | --- | --- | --- | --- |",
        *lignes("à la suite", suite), *lignes("ensemble", ensemble), ""])


def main(argv: list) -> int:
    if argv and not (argv[0].isdigit() and 2 <= int(argv[0]) <= 8):
        print("Usage : py agents-paralleles/00-essai-pc/essai_agents.py [nombre d'agents, de 2 à 8]")
        return 2
    nombre = int(argv[0]) if argv else 3
    commande = cw.find_binary(RACINE)
    if not commande:
        print("CSAgent est introuvable : placez-le à côté de FlowPortal, dans le PATH, ou indiquez CSAGENT_BIN.")
        return 2
    dossier = Path(tempfile.mkdtemp(prefix="essai-agents-"))
    try:
        print(f"{nombre} agents l'un après l'autre…", flush=True)
        suite = serie(commande, dossier, nombre, ensemble=False)
        print(f"{nombre} agents en même temps…\n", flush=True)
        ensemble = serie(commande, dossier, nombre, ensemble=True)
    except (RuntimeError, OSError) as exc:
        print(exc)
        return 1
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    texte = bilan(suite, ensemble, commande)
    print(texte)
    sortie = RACINE / "tmp" / "essai-agents.md"
    sortie.parent.mkdir(exist_ok=True)
    sortie.write_text(texte, encoding="utf-8")
    print(f"Bilan écrit dans {sortie}")
    return 0 if all(r["ok"] for r in suite["reponses"] + ensemble["reponses"]) else 1


if __name__ == "__main__":
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
