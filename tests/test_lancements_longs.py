"""Lancements longs depuis le portail : seule l'attente d'une réponse humaine est limitée (DUREE_MAX)."""

import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import test_reprise_portail as base
from formulaire import lire_prompt

LONG = """name: long
steps:
  - id: attendre
    type: python
    code: |
      import time
      time.sleep(1.5)
  - id: fin
    type: end
    message: arrivé
"""

LONG_PUIS_VALIDATION = """name: long
steps:
  - id: attendre
    type: python
    code: |
      import time
      time.sleep(1)
  - id: valider
    type: human_approval
    message: OK ?
    on_approve: oui
    on_reject: oui
  - id: oui
    type: end
"""


class LancementsLongsTests(base.ReprisePortailTests):
    """Même portail de test ; les tests hérités ne sont pas rejoués ici (voir load_tests)."""

    def test_long_lancement_va_au_bout(self):
        self.ecrire("long.yaml", LONG)
        with mock.patch.object(self.app, "DUREE_MAX", 0.3):
            self.app.portal_run("long.yaml", {})
            rec = self.attendre_fin()
        self.assertEqual((rec["status"], self.recus("workflow_error")), ("ok", []))
        self.assertEqual(len(self.recus("portal_run_saved")), 1)

    def test_un_seul_lancement_a_la_fois(self):
        self.ecrire("long.yaml", LONG)
        with mock.patch.object(self.app, "DUREE_MAX", 0.3):
            self.app.portal_run("long.yaml", {})
            time.sleep(0.8)                                 # au-delà de DUREE_MAX, le moteur tourne encore
            portail = self.app.portal_run("e.yaml", {})
            classique = self.app.run_workflow(str(self.root / "workflows" / "e.yaml"))
            self.assertEqual(self.attendre_fin()["file"], "long.yaml")
        for refus in (portail, classique):
            self.assertFalse(refus["ok"])
            self.assertIn("déjà en cours", refus["error"])

    def test_interface_classique_lance_quand_rien_ne_tourne(self):
        self.assertTrue(self.app.run_workflow(str(self.root / "workflows" / "e.yaml"))["ok"])
        self.assertEqual(self.attendre_fin()["file"], "e.yaml")

    def test_le_delai_de_reponse_part_de_la_question(self):
        """une validation demandée tard laisse le délai entier pour répondre"""
        self.ecrire("long.yaml", LONG_PUIS_VALIDATION)
        with mock.patch.object(self.app, "DUREE_MAX", 1.5):
            self.app.portal_run("long.yaml", {})
            self.attendre_validation()
            time.sleep(1)                                   # plus de 2 s depuis le début, 1 s depuis la question
            self.app.resolve_approval("approved")
            self.assertEqual(self.attendre_fin()["status"], "ok")

    def test_accord_donne_apres_le_delai_de_silence(self):
        """`timeout` limite le silence de CSAgent, pas le temps de réflexion de la personne"""
        accord = threading.Event()

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def envoyer(self, kind, data):
                self.wfile.write(b"data: " + json.dumps({"type": kind, "data": data}).encode() + b"\n\n")

            def do_POST(self):
                if self.path == "/api/confirm":
                    # à lire avant de répondre : sinon Windows peut couper la connexion et l'accord semble perdu
                    self.rfile.read(int(self.headers["Content-Length"]))
                    accord.set()
                    self.send_response(200)
                    self.end_headers()
                    return
                lire_prompt(self)
                self.send_response(200)
                self.end_headers()
                self.envoyer("confirm", {"tool": "write_file"})
                if accord.wait(10):
                    self.envoyer("thought", "écrit")
                    self.envoyer("done", "")

        serveur = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=serveur.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(serveur.server_close)
        self.addCleanup(serveur.shutdown)
        self.ecrire("agent.yaml", f"""name: agent
steps:
  - id: a
    type: agent
    prompt: écris
    timeout: 2
    csagent_url: http://127.0.0.1:{serveur.server_port}
""")
        with mock.patch.dict(base.os.environ, {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}):
            self.app.portal_run("agent.yaml", {})
            self.attendre_validation()
            time.sleep(3)
            self.app.resolve_approval("approved")
            rec = self.app.portal_run_detail(self.attendre_fin()["id"])["run"]
        self.assertEqual(rec["status"], "ok", rec["steps"][0].get("output"))


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(LancementsLongsTests(n) for n in vars(LancementsLongsTests) if n.startswith("test_"))


if __name__ == "__main__":
    unittest.main()
