import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


import threading
import time


class Annulation(Base):

    def test_arret_rapide(self):
        """un arrêt interrompt une branche de 5 s en moins de 3 s"""
        stop = threading.Event()
        threading.Timer(0.5, stop.set).start()
        t0 = time.time()
        m, ev, _ = lancer("""
name: p
steps:
  - id: c
    type: parallel
    branches:
      long: {type: python, code: "import time; time.sleep(5)"}
      court: {type: transform, expression: "'x'"}
""", cancel=stop)
        self.assertIn("c", m.ctx, "À FAIRE : étape parallel absente")
        self.assertLess(time.time() - t0, 3)



if __name__ == "__main__":
    unittest.main()
