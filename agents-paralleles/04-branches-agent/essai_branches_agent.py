"""Essaie des agents dans une étape `parallel` sur ce PC, avec le vrai CSAgent et le vrai modèle.

    py agents-paralleles/04-branches-agent/essai_branches_agent.py

FlowPortal peut rester ouvert : l'essai travaille dans un dossier temporaire. Sept questions environ sont posées au modèle.
Pour essayer un autre csagent que celui de FlowPortal, indiquez son chemin dans la variable CSAGENT_BIN.
"""
import contextlib
import io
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
from engine import WorkflowEngine  # noqa: E402

CODES = {"paris": "mimosa-4172", "lyon": "tulipe-9035", "lille": "jasmin-2618"}
LIRE = """name: essai
inputs: {url: "", cle: ""}
steps:
  - id: avis
    type: parallel
    branches:
%s
  - id: synthese
    type: agent
    csagent_url: "{{url}}"
    csagent_key: "{{cle}}"
    prompt: |
      Voici trois codes : {{avis.paris.data.code}}, {{avis.lyon.data.code}}, {{avis.lille.data.code}}.
      Recopie-les sur une seule ligne, séparés par une virgule, sans utiliser d'outil.
""" % "\n".join(f"""      {ville}:
        type: agent
        prompt: "Lis le fichier {ville}.txt et donne le code qu'il contient."
        output_schema: {{required: [code], properties: {{code: {{type: string}}}}}}""" for ville in CODES)
ARRETER = """name: arret
steps:
  - id: longs
    type: parallel
    branches:
""" + "\n".join(f"""      {n}: {{type: agent, prompt: "Sans outil, écris une histoire de deux mille mots sur {n}."}}"""
                for n in ("ours", "loup", "renard"))


def lancer(texte: str, **options) -> tuple:
    """(moteur, événements avec leur instant, résultat). L'affichage du moteur est masqué."""
    Path("essai.yaml").write_text(texte, encoding="utf-8")
    evenements = []
    with contextlib.redirect_stdout(io.StringIO()):
        moteur = WorkflowEngine("essai.yaml", event_callback=lambda ev: evenements.append((time.monotonic(), ev)), **options)
        return moteur, evenements, moteur.run()


def trois_agents_et_synthese(commande) -> tuple:
    with ad.agent_dedie(Path.cwd(), command=commande) as principal:      # tient la place du CSAgent du portail
        moteur, evenements, r = lancer(LIRE, inputs={"url": principal.url, "cle": principal.cle})
    durees = {ev["step_id"]: ev["duration"] for _, ev in evenements if ev["type"] in ("step_done", "step_error") and "duration" in ev}
    avis = moteur.ctx.get("avis", {})
    bons = [v for v, code in CODES.items() if code in str(avis.get(v, {}).get("data"))]
    synthese = str(moteur.ctx.get("synthese", {}).get("output", ""))
    total, chacun = durees.get("avis", 0), [durees.get(f"avis/{v}", 0) for v in CODES]
    return r["status"] == "done" and len(bons) == 3 and all(c in synthese for c in CODES.values()) and total < sum(chacun), (
        f"{len(bons)}/3 codes trouvés ; étape : {total:.1f} s, agents : {', '.join(f'{d:.1f} s' for d in chacun)}"
        f"\n        synthèse : {synthese[:200]}" + ("" if r["status"] == "done" else f"\n        erreur : {r['message'][:400]}"))


def arreter(commande) -> tuple:
    stop, demande, agents = threading.Event(), [], []

    def quand_ils_travaillent():
        fin = time.monotonic() + 60
        while len(agents) < 3 and time.monotonic() < fin:
            agents[:] = [a.proc for a in list(ad._actifs.values()) if a.proc and cw.port_open(a.url, 0.3)]
            time.sleep(0.05)
        time.sleep(1)                             # le modèle a commencé à répondre
        demande.append(time.monotonic())
        stop.set()

    threading.Thread(target=quand_ils_travaillent, daemon=True).start()
    _, _, r = lancer(ARRETER, cancel=stop)
    if not demande:
        return False, f"l'étape a fini avant l'arrêt : {r['message'][:400]}"
    delai, vivants = time.monotonic() - demande[0], sum(p.poll() is None for p in agents)
    return r["status"] == "cancelled" and len(agents) == 3 and not vivants and delai < 3, (
        f"{len(agents)} agents lancés, arrêtés en {delai:.1f} s, {vivants} encore actif(s)")


def main() -> int:
    commande = cw.find_binary(Path.cwd(), RACINE)
    if not commande:
        print("CSAgent est introuvable : placez-le à côté de FlowPortal, dans le PATH, ou indiquez CSAGENT_BIN.")
        return 2
    print(f"CSAgent utilisé : {commande[0]}")
    depart, dossier, tout = Path.cwd(), Path(tempfile.mkdtemp(prefix="essai-branches-")), True
    try:
        os.chdir(dossier)
        for ville, code in CODES.items():
            Path(f"{ville}.txt").write_text(f"Le code est {code}.\n", encoding="utf-8")
        for nom, essai in (("Trois agents, puis une synthèse", trois_agents_et_synthese), ("Arrêter trois agents", arreter)):
            try:
                bon, detail = essai(commande)
            except ad.AgentIndisponible as exc:
                bon, detail = False, str(exc)
            tout = tout and bon
            print(f"{'OK   ' if bon else 'ÉCHEC'} {nom} : {detail}", flush=True)
    finally:
        ad.fermer()
        os.chdir(depart)                          # Windows n'efface pas le dossier courant
        shutil.rmtree(dossier, ignore_errors=True)
    print("Tout est bon." if tout else "Copiez ces lignes dans la discussion.")
    return 0 if tout else 1


if __name__ == "__main__":
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
