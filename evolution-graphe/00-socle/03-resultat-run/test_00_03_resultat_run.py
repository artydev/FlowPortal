import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class ResultatRun(Base):

    def test_succes(self):
        """un workflow terminé renvoie status done et le message de end"""
        m, ev, r = lancer("""
name: ok
steps:
  - id: fin
    type: end
    message: "terminé"
""")
        self.assertIsInstance(r, dict, "À FAIRE : run() doit renvoyer un dict")
        self.assertEqual(r["status"], "done")
        self.assertEqual(r["message"], "terminé")
        self.assertIs(r["ctx"], m.ctx)

    def test_erreur(self):
        """une étape en échec renvoie status error"""
        m, ev, r = lancer("""
name: ko
steps:
  - id: casse
    type: python
    code: "raise SystemExit(3)"
  - id: fin
    type: end
""")
        self.assertIsInstance(r, dict, "À FAIRE : run() doit renvoyer un dict")
        self.assertEqual(r["status"], "error")

    def test_annulation(self):
        """un arrêt demandé renvoie status cancelled"""
        import threading
        stop = threading.Event()

        def cb(ev):
            if ev.get("type") == "step_done" and ev.get("step_id") == "a":
                stop.set()
        m, ev, r = lancer("""
name: stop
steps:
  - id: a
    type: transform
    expression: "'x'"
  - id: b
    type: transform
    expression: "'y'"
""", cancel=stop, event_callback=cb)
        self.assertNotIn("b", etapes_demarrees(ev))
        self.assertIsInstance(r, dict, "À FAIRE : run() doit renvoyer un dict")
        self.assertEqual(r["status"], "cancelled")



if __name__ == "__main__":
    unittest.main()
