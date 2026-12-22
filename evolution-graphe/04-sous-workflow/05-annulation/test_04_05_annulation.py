import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class Annulation(Base):

    def test_arret_dans_l_enfant(self):
        """un arrêt pendant l'enfant empêche ses étapes suivantes"""
        import threading
        stop = threading.Event()

        def cb(ev):
            if ev.get("type") == "step_done" and ev.get("step_id") == "appel/a":
                stop.set()
        enfant = """
name: enfant
steps:
  - id: a
    type: transform
    expression: "'x'"
  - id: b
    type: transform
    expression: "'y'"
"""
        m, ev, r = lancer("""
name: p
steps:
  - id: appel
    type: workflow
    path: enfant.yaml
  - id: fin
    type: end
""", fichiers={"enfant.yaml": enfant}, cancel=stop, event_callback=cb)
        self.assertIn("appel/a", etapes_demarrees(ev), "À FAIRE : étape workflow absente")
        self.assertNotIn("appel/b", etapes_demarrees(ev))
        self.assertNotIn("fin", etapes_demarrees(ev))



if __name__ == "__main__":
    unittest.main()
