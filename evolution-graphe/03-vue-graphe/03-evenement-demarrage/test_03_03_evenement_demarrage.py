import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class EvenementDemarrage(Base):

    def test_next_if_dans_workflow_start(self):
        """workflow_start contient next_if pour chaque étape"""
        m, ev, _ = lancer("""
name: d
steps:
  - id: statut
    type: transform
    expression: "'VERT'"
    next_if:
      - when: {"==": [{"var": "statut.output"}, "ROUGE"]}
        goto: alerte
      - goto: fin
  - id: alerte
    type: log
    message: "x"
  - id: fin
    type: end
""")
        depart = next(e for e in ev if e.get("type") == "workflow_start")
        statut = next(s for s in depart["steps"] if s["id"] == "statut")
        self.assertIn("next_if", statut, "À FAIRE : next_if absent de workflow_start")
        self.assertEqual([b.get("goto") for b in statut["next_if"]], ["alerte", "fin"])



if __name__ == "__main__":
    unittest.main()
