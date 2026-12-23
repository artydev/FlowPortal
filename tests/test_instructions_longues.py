"""Étape `agent` : l'instruction part en POST, donc sans limite de longueur (en GET, CSAgent refusait au-delà de 8 000
caractères encodés environ)."""

import contextlib
import io
import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import nodes.agent_node  # noqa: F401,E402  (enregistre l'étape)
from formulaire import lire_prompt  # noqa: E402
from nodes import REGISTRY  # noqa: E402


class InstructionsLonguesTests(unittest.TestCase):

    def setUp(self):
        self.requetes, self.prompts, self.accords, self.alertes = [], [], [], []
        self.evenements = [("thought", "réponse"), ("done", "")]
        self.refus = None                            # (code, corps) : réponse d'erreur du faux CSAgent
        test = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                test.requetes.append((self.path, self.headers.get("Authorization")))
                if self.path == "/api/confirm":
                    test.accords.append(self.rfile.read(int(self.headers["Content-Length"])))
                    self.send_response(200)
                    self.end_headers()
                    return
                test.prompts.append(lire_prompt(self))
                self.send_response(test.refus[0] if test.refus else 200)
                self.end_headers()
                if test.refus:
                    self.wfile.write(test.refus[1].encode())
                    return
                for kind, data in test.evenements:
                    self.wfile.write(b"data: " + json.dumps({"type": kind, "data": data}).encode() + b"\n\n")

        serveur = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=serveur.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(serveur.server_close)
        self.addCleanup(serveur.shutdown)
        self.url = f"http://127.0.0.1:{serveur.server_port}"
        sans_proxy = mock.patch.dict(os.environ, {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"})
        sans_proxy.start()
        self.addCleanup(sans_proxy.stop)

    def demander(self, prompt, **params):
        with contextlib.redirect_stdout(io.StringIO()):
            return REGISTRY["agent"]({"prompt": prompt, "csagent_url": self.url, "csagent_key": "cle", "timeout": 10,
                                      **params})

    def test_50000_caracteres_accentues(self):
        prompt = "é" * 50_000
        self.assertEqual(self.demander(prompt)["output"], "réponse")
        self.assertEqual(self.prompts, [prompt])

    def test_rien_dans_l_adresse(self):
        self.demander("mot de passe : 1234")
        self.assertEqual(self.requetes, [("/api/chat", "Bearer cle")])

    def test_texte_transmis_tel_quel(self):
        """retours à la ligne, tirets, guillemets, & et % : rien n'est transformé"""
        prompt = 'a\nb\r\n\r\n--c\r\n--\r\n"d" & e=1 100% + 😀\n{"f": "g"}'
        self.demander(prompt)
        self.assertEqual(self.prompts, [prompt])

    def test_accord_demande_en_cours_de_route(self):
        self.evenements = [("confirm", {"tool": "write_file"}), ("thought", "écrit"), ("done", "")]
        self.assertEqual(self.demander("x" * 20_000, auto_confirm=True)["output"], "écrit")
        self.assertEqual(self.accords, [b"true"])

    def test_cle_refusee(self):
        self.refus = (401, "Unauthorized")
        resultat = self.demander("x")
        self.assertEqual(resultat["status"], "error")
        self.assertIn("clé d'API", resultat["output"])

    def test_autre_refus_donne_la_raison_de_csagent(self):
        self.refus = (400, "Missing 'prompt' field")
        resultat = self.demander("")
        self.assertEqual(resultat["status"], "error")
        self.assertIn("Missing 'prompt' field", resultat["output"])
        self.assertNotIn("clé d'API", resultat["output"])


if __name__ == "__main__":
    unittest.main()
