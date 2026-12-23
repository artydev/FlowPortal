"""Où passe le temps d'un agent de branche ? Mesure trois agents l'un après l'autre, puis les trois ensemble.

    py agents-paralleles/04-branches-agent/diagnostic_durees.py

Chaque agent lit un petit fichier, comme dans essai_branches_agent.py : six questions, soit douze appels au modèle environ.
Quand le fournisseur refuse un appel parce qu'il y en a trop (429), CSAgent attend et réessaie sans le dire. Ici, il a
l'ordre de ne pas réessayer : un refus s'affiche donc tout de suite, comme une erreur, au lieu de ressembler à une lenteur.
"""
import os
import shutil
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

CODES = {"paris": "mimosa-4172", "lyon": "tulipe-9035", "lille": "jasmin-2618"}
SCHEMA = {"required": ["code"], "properties": {"code": {"type": "string"}}}


def mesurer(ville: str, commande: list) -> str:
    """Une ligne : la durée de chaque phase, puis l'instant de chaque événement depuis l'envoi de la question."""
    etapes, evenements, debut = [], [], time.monotonic()

    def phase(nom):
        nonlocal debut
        maintenant = time.monotonic()
        etapes.append(f"{nom} {maintenant - debut:.1f} s")
        debut = maintenant

    def noter(ev):
        quoi, data = ev["type"].removeprefix("agent_"), ev.get("data")
        if quoi == "call":
            quoi = f"appelle {data.get('n')}"
        elif quoi == "warning":
            quoi = f"ALERTE {' '.join(str(data).split())[:200]}"
        elif quoi == "thought":
            quoi = "texte du modèle"
        else:
            return
        evenements.append(f"{time.monotonic() - debut:.1f} s {quoi}")

    try:
        ad.exiger_lecture_seule(commande)
        phase("vérification")
        with ad.agent_dedie(Path.cwd(), command=commande, lecture_seule=True, options=["--max-retries", "1"]) as agent:
            phase("démarrage")
            r = REGISTRY["agent"]({"prompt": f"Lis le fichier {ville}.txt et donne le code qu'il contient.", "timeout": 180,
                                   "output_schema": SCHEMA, "csagent_url": agent.url, "csagent_key": agent.cle,
                                   "_callback": noter})
            phase("question")
        phase("arrêt")
    except Exception as exc:                      # un agent en échec n'arrête pas la mesure des autres
        r = {"status": "error", "output": f"{type(exc).__name__} : {exc}"}
    if r["status"] != "ok":
        fin = f"ERREUR {' '.join(str(r['output']).split())[:400]}"
    else:
        fin = "bon code" if CODES[ville] in str(r["data"]) else f"MAUVAIS CODE {r['data']}"
    return f"  {ville:<6} {' ; '.join(etapes)} ; {fin}\n         pendant la question : {' ; '.join(evenements) or 'rien'}"


def serie(titre: str, commande: list, ensemble: bool) -> None:
    ad._sait_lire_seulement.clear()               # chaque série refait la vérification de --read-only
    lignes, debut = {}, time.monotonic()

    def un(ville):
        lignes[ville] = mesurer(ville, commande)

    fils = [threading.Thread(target=un, args=(v,)) for v in CODES]
    for fil in fils:
        fil.start()
        if not ensemble:
            fil.join()
    for fil in fils:
        fil.join()
    print(f"{titre} : {time.monotonic() - debut:.1f} s mesurées\n" + "\n".join(lignes[v] for v in CODES), flush=True)


def main() -> int:
    commande = cw.find_binary(Path.cwd(), RACINE)
    if not commande:
        print("CSAgent est introuvable : placez-le à côté de FlowPortal, dans le PATH, ou indiquez CSAGENT_BIN.")
        return 2
    print(f"CSAgent utilisé : {commande[0]}", flush=True)
    depart, dossier = Path.cwd(), Path(tempfile.mkdtemp(prefix="diagnostic-agents-"))
    try:
        os.chdir(dossier)
        for ville, code in CODES.items():
            Path(f"{ville}.txt").write_text(f"Le code est {code}.\n", encoding="utf-8")
        serie("L'un après l'autre", commande, ensemble=False)
        serie("Ensemble", commande, ensemble=True)
    finally:
        ad.fermer()
        os.chdir(depart)
        shutil.rmtree(dossier, ignore_errors=True)
    print("Copiez toutes ces lignes dans la discussion.")
    return 0


if __name__ == "__main__":
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
