"""Faux CSAgent pour les tests : `fake_csagent.py --api --yes --port N --api-key K …` (même ligne de commande que le vrai).

Variables : FAKE_LOG (fichier où écrire la ligne de commande reçue), FAKE_MODE = crash | hang | slow | silent | normal,
FAKE_MEM=1 (crée le dossier de mémoire `--mem`, comme le vrai), FAKE_ANCIEN=1 (version sans `--read-only`, qui l'ignore sans
rien dire, comme le vrai), FAKE_AIDES (fichier où ajouter une ligne à chaque `--help`), FAKE_SUIVI (fichier où ajouter
« début » et « fin » de chaque question, avec le port et `--read-only`).

L'instruction peut dire quoi faire : [attends 1.5], [réponds …], [puis …] (réponse aux questions suivantes), [erreur …],
[pense …] et [outil …] (une réflexion, un appel de read_file sur ce fichier, envoyés avant l'attente),
[coupe] (ferme la connexion sans finir), [meurs] (le processus s'arrête)."""
import argparse
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from formulaire import lire_prompt

for flux in (sys.stdout, sys.stderr):             # le vrai écrit en UTF-8 ; Python, sous Windows, prendrait l'encodage du système
    flux.reconfigure(encoding="utf-8")

ap = argparse.ArgumentParser()
ap.add_argument("--api", action="store_true")
ap.add_argument("--yes", action="store_true")
ap.add_argument("--no-route", action="store_true")
ap.add_argument("--no-distill", action="store_true")
if not os.environ.get("FAKE_ANCIEN"):
    ap.add_argument("--read-only", action="store_true")
ap.add_argument("--port", type=int, required=True)
ap.add_argument("--api-key", required=True)
ap.add_argument("--model")
ap.add_argument("--mem")
if "--help" in sys.argv and os.environ.get("FAKE_AIDES"):
    with open(os.environ["FAKE_AIDES"], "a", encoding="utf-8") as f:
        f.write("aide\n")
args = ap.parse_known_args()[0]

if os.environ.get("FAKE_LOG"):
    with open(os.environ["FAKE_LOG"], "w", encoding="utf-8") as f:
        json.dump({"argv": sys.argv[1:], "cwd": os.getcwd(), "pid": os.getpid()}, f)
if os.environ.get("FAKE_MEM") and args.mem:
    os.makedirs(args.mem, exist_ok=True)
    with open(os.path.join(args.mem, "conversation.json"), "w", encoding="utf-8") as f:
        f.write("[]")
mode = os.environ.get("FAKE_MODE", "normal")
if mode == "crash":
    print("ALBERT_API_KEY manquante", flush=True)
    sys.exit(3)
if mode == "hang":
    time.sleep(300)
if mode == "slow":
    time.sleep(float(os.environ.get("FAKE_DELAY", "1.5")))


questions = 0


def suivre(quoi):
    if os.environ.get("FAKE_SUIVI"):
        with open(os.environ["FAKE_SUIVI"], "a", encoding="utf-8") as f:
            f.write(json.dumps({"quoi": quoi, "port": args.port, "pid": os.getpid(),
                                "lecture_seule": "--read-only" in sys.argv}) + "\n")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def envoyer(self, kind, data):
        self.wfile.write(b"data: " + json.dumps({"type": kind, "data": data}).encode() + b"\n\n"); self.wfile.flush()

    def do_POST(self):
        global questions
        ordres = dict(re.findall(r"\[(\w+) ?([^\]]*)\]", lire_prompt(self) or ""))
        if self.headers.get("Authorization") != f"Bearer {args.api_key}":
            self.send_response(401); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        questions += 1
        suivre("début")
        if "pense" in ordres:
            self.envoyer("thought", ordres["pense"])
        if "outil" in ordres:
            self.envoyer("call", {"n": "read_file", "a": json.dumps({"path": ordres["outil"]})})
        time.sleep(float(ordres.get("attends", 0)))
        suivre("fin")
        if "meurs" in ordres:
            print("plus de mémoire", flush=True)
            os._exit(7)
        reponse = ordres.get("réponds", "réponse du faux CSAgent")
        if questions > 1:
            reponse = ordres.get("puis", reponse)
        fin = [] if "coupe" in ordres else [("error", ordres["erreur"])] if "erreur" in ordres else [("done", "")]
        for kind, data in [("thought", reponse), *fin]:
            self.envoyer(kind, data)
        if mode == "silent":
            threading.Event().wait(300)


ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
