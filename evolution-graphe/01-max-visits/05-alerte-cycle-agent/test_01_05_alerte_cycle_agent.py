import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


CYCLE = """
name: c
steps:
  - id: tester
    type: transform
    expression: "'ko'"
    next_if:
      - when: {"==": [{"var": "tester.output"}, "ok"]}
        goto: fin
      - goto: corriger
  - id: corriger
    type: agent
    prompt: "corrige"
{extra}
    next: tester
  - id: fin
    type: end
"""


class AlerteCycle(unittest.TestCase):

    def test_alerte_sans_max_visits(self):
        """agent dans un cycle sans max_visits : avertissement"""
        msgs = avertissements(CYCLE.replace("{extra}", ""))
        self.assertTrue([m for m in msgs if "corriger" in m and "max_visits" in m])

    def test_pas_d_alerte_avec_max_visits(self):
        """agent dans un cycle avec max_visits : pas d'avertissement"""
        msgs = avertissements(CYCLE.replace("{extra}", "    max_visits: 3"))
        self.assertFalse([m for m in msgs if "corriger" in m and "cycle" in m.lower()])

    def test_pas_d_alerte_hors_cycle(self):
        """agent hors cycle : pas d'avertissement"""
        y = """
name: lineaire
steps:
  - id: corriger
    type: agent
    prompt: "corrige"
  - id: fin
    type: end
"""
        self.assertFalse([m for m in avertissements(y) if "cycle" in m.lower()])



if __name__ == "__main__":
    unittest.main()
