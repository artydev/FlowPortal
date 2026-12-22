import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


BOUCLE = """
name: visites
steps:
  - id: a
    type: transform
    expression: "'x'"
    next_if:
      - when: {">=": [{"var": "a.visits"}, 3]}
        goto: fin
      - goto: a
  - id: fin
    type: end
    message: "{{a.visits}}"
"""


class Compteur(Base):

    def test_visits_dans_ctx(self):
        """ctx[a]['visits'] vaut le nombre de passages"""
        m, ev, _ = lancer(BOUCLE)
        self.assertEqual(etapes_demarrees(ev).count("a"), 3,
                         "À FAIRE : a.visits absent, la boucle tourne jusqu'à MAX_STEP_RUNS")
        self.assertEqual(m.ctx["a"].get("visits"), 3)

    def test_visits_dans_un_gabarit(self):
        """{{a.visits}} est utilisable dans un message"""
        m, ev, _ = lancer(BOUCLE)
        self.assertEqual(m.ctx.get("fin", {}).get("output"), "3")

    def test_un_seul_passage(self):
        """une étape exécutée une fois a visits == 1"""
        m, ev, _ = lancer("""
name: simple
steps:
  - id: a
    type: transform
    expression: "'x'"
""")
        self.assertEqual(m.ctx["a"].get("visits"), 1)



if __name__ == "__main__":
    unittest.main()
