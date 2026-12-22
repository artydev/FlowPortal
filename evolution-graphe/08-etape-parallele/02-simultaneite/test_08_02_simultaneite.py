import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


import time

DORMIR = "import time; time.sleep(0.8)"


class Simultaneite(Base):

    def test_duree_totale(self):
        """deux attentes de 0,8 s prennent moins de 1,4 s"""
        t0 = time.time()
        m, ev, _ = lancer(f"""
name: p
steps:
  - id: collecte
    type: parallel
    branches:
      a: {{type: python, code: "{DORMIR}"}}
      b: {{type: python, code: "{DORMIR}"}}
""")
        self.assertEqual(m.ctx.get("collecte", {}).get("status"), "ok", "À FAIRE : étape parallel absente")
        self.assertLess(time.time() - t0, 1.4)



if __name__ == "__main__":
    unittest.main()
