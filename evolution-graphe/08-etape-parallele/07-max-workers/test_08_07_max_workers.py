import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


import time


class MaxWorkers(Base):

    def test_en_serie(self):
        """max_workers: 1 exécute les branches l'une après l'autre"""
        t0 = time.time()
        m, ev, _ = lancer("""
name: p
steps:
  - id: c
    type: parallel
    max_workers: 1
    branches:
      a: {type: python, code: "import time; time.sleep(0.5)"}
      b: {type: python, code: "import time; time.sleep(0.5)"}
""")
        self.assertEqual(m.ctx.get("c", {}).get("status"), "ok", "À FAIRE : étape parallel absente")
        self.assertGreaterEqual(time.time() - t0, 1.0)



if __name__ == "__main__":
    unittest.main()
