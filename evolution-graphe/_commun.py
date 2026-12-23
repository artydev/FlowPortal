"""Outils partagés par les tests de evolution-graphe/.

Chaque fichier de test fait :

    import sys, pathlib
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
    from _commun import *

Le dossier evolution-graphe/ se place à la racine du dépôt FlowPortal (à côté de engine.py).
La racine est trouvée en remontant jusqu'au premier dossier qui contient engine.py ;
la variable d'environnement FLOWPORTAL_ROOT permet de la forcer.
"""

import importlib
import json
import os
import socket
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

__all__ = ["ROOT", "unittest", "Path", "tempfile", "json", "os",
           "exiger", "lancer", "verifier", "erreurs", "avertissements", "types_evenements",
           "etapes_demarrees", "FauxCSAgent", "Base"]


def _trouver_racine() -> Path:
    env = os.environ.get("FLOWPORTAL_ROOT")
    if env:
        return Path(env).resolve()
    ici = Path(__file__).resolve().parent
    for dossier in (ici, *ici.parents):
        if (dossier / "engine.py").exists():
            return dossier
    raise RuntimeError("engine.py introuvable : placez evolution-graphe/ dans le dépôt FlowPortal "
                       "ou définissez FLOWPORTAL_ROOT")


ROOT = _trouver_racine()

# Le faux CSAgent écoute sur 127.0.0.1 : il ne doit jamais passer par un proxy d'entreprise.
for _var in ("NO_PROXY", "no_proxy"):
    _deja = os.environ.get(_var, "")
    os.environ[_var] = ",".join(x for x in (_deja, "127.0.0.1", "localhost") if x)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def exiger(module: str, attribut: str | None = None):
    """Importe module(.attribut) ; s'il n'existe pas encore, le test échoue avec « À FAIRE »
    (échec, pas erreur : le lanceur compte ces tests comme « à implémenter »)."""
    try:
        mod = importlib.import_module(module)
    except ImportError as exc:
        raise AssertionError(f"À FAIRE : module « {module} » absent ({exc})")
    if attribut is None:
        return mod
    if not hasattr(mod, attribut):
        raise AssertionError(f"À FAIRE : « {module}.{attribut} » absent")
    return getattr(mod, attribut)


def lancer(yaml_text: str, dossier: str | Path | None = None, fichiers: dict | None = None, **kwargs):
    """Écrit le workflow dans un dossier temporaire, l'exécute, renvoie (moteur, événements, résultat).

    fichiers : {nom: texte} écrits à côté du workflow (sous-workflows, scripts…).
    kwargs   : passés à WorkflowEngine (inputs, cancel, checkpoint_dir…).
    `résultat` est ce que renvoie run() (None tant que l'étape 00.03 n'est pas faite)."""
    from engine import WorkflowEngine
    evenements = []
    tmp = None
    if dossier is None:
        tmp = tempfile.TemporaryDirectory()
        dossier = tmp.name
    dossier = Path(dossier)
    try:
        for nom, texte in (fichiers or {}).items():
            p = dossier / nom
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(texte, encoding="utf-8")
        chemin = dossier / "wf.yaml"
        chemin.write_text(yaml_text, encoding="utf-8")
        cb = kwargs.pop("event_callback", None)

        def collecter(ev):
            evenements.append(ev)
            if cb:
                cb(ev)

        try:
            moteur = WorkflowEngine(str(chemin), event_callback=collecter, **kwargs)
        except TypeError as exc:                       # paramètre pas encore accepté par le moteur
            if "unexpected keyword" in str(exc):
                raise AssertionError(f"À FAIRE : WorkflowEngine n'accepte pas encore ce paramètre ({exc})")
            raise
        resultat = moteur.run()
        return moteur, evenements, resultat
    finally:
        if tmp is not None:
            tmp.cleanup()


def verifier(yaml_text: str) -> list:
    """schema.check sur un texte YAML : [(niveau, ligne, message)]."""
    import schema
    return schema.check(yaml_text)


def erreurs(yaml_text: str) -> list:
    return [m for niveau, _, m in verifier(yaml_text) if niveau == "error"]


def avertissements(yaml_text: str) -> list:
    return [m for niveau, _, m in verifier(yaml_text) if niveau == "warn"]


def types_evenements(evenements) -> list:
    return [e.get("type") for e in evenements]


def etapes_demarrees(evenements) -> list:
    """Ids des étapes dans l'ordre où elles ont démarré (une entrée par passage)."""
    return [e.get("step_id") for e in evenements if e.get("type") == "step_start"]


def _port_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class FauxCSAgent:
    """Petit serveur SSE qui imite CSAgent --api pour les tests des étapes agent / route.

    reponses : liste de textes ; chaque appel à /api/chat renvoie le suivant (le dernier est répété).
    prompts  : les prompts reçus, dans l'ordre.

        with FauxCSAgent(['{"categorie": "bug", "urgence": 4}']) as agent:
            yaml = f"... csagent_url: {agent.url}\\n    csagent_key: {agent.cle} ..."
    """

    cle = "cle-de-test"

    def __init__(self, reponses):
        self.reponses = list(reponses) or [""]
        self.prompts: list = []
        self.port = _port_libre()
        self.url = f"http://127.0.0.1:{self.port}"
        faux = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                corps = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                if self.path == "/api/confirm":
                    self.send_response(200); self.end_headers(); self.wfile.write(b"true"); return
                if self.headers.get("Authorization") != f"Bearer {faux.cle}":
                    self.send_response(401); self.end_headers(); return
                frontiere = self.headers["Content-Type"].split("boundary=")[1].encode()
                champ = next(p for p in corps.split(b"--" + frontiere) if b'name="prompt"' in p)
                faux.prompts.append(champ.partition(b"\r\n\r\n")[2].removesuffix(b"\r\n").decode("utf-8"))
                i = min(len(faux.prompts) - 1, len(faux.reponses) - 1)
                texte = faux.reponses[i]
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for kind, data in (("thought", texte), ("done", "")):
                    self.wfile.write(b"data: " + json.dumps({"type": kind, "data": data}).encode() + b"\n\n")
                    self.wfile.flush()

        self._serveur = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        self._fil = threading.Thread(target=self._serveur.serve_forever, daemon=True)

    def __enter__(self):
        self._fil.start()
        return self

    def __exit__(self, *exc):
        self._serveur.shutdown()
        self._serveur.server_close()

    def etape(self) -> str:
        """Lignes YAML à ajouter à une étape agent / route pour viser ce faux CSAgent."""
        return f"csagent_url: {self.url}\n    csagent_key: {self.cle}\n    timeout: 10"


class Base(unittest.TestCase):
    """Classe de base : un dossier temporaire par test (self.dossier)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dossier = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()
