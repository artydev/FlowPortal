import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class Evenements(Base):

    def test_ids_de_branches(self):
        """les branches émettent step_start et step_done préfixés"""
        m, ev, _ = lancer("""
name: p
steps:
  - id: collecte
    type: parallel
    branches:
      a: {type: transform, expression: "'A'"}
      b: {type: transform, expression: "'B'"}
""")
        self.assertEqual(sorted(s for s in etapes_demarrees(ev) if "/" in s), ["collecte/a", "collecte/b"])
        finies = {e.get("step_id") for e in ev if e.get("type") == "step_done"}
        self.assertTrue({"collecte/a", "collecte/b"} <= finies)



if __name__ == "__main__":
    unittest.main()
