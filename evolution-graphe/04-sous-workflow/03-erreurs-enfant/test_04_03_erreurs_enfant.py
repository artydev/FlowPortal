import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


ENFANT_KO = """
name: enfant
steps:
  - id: casse
    type: python
    code: "raise SystemExit(2)"
"""


class ErreursEnfant(Base):

    def test_parent_arrete(self):
        """l'erreur de l'enfant arrête le parent"""
        m, ev, _ = lancer("""
name: parent
steps:
  - id: appel
    type: workflow
    path: enfant.yaml
  - id: fin
    type: end
""", fichiers={"enfant.yaml": ENFANT_KO})
        self.assertEqual(m.ctx.get("appel", {}).get("status"), "error")
        self.assertNotIn("fin", etapes_demarrees(ev))

    def test_continue_on_error(self):
        """avec continue_on_error, le parent continue"""
        m, ev, _ = lancer("""
name: parent
steps:
  - id: appel
    type: workflow
    path: enfant.yaml
    continue_on_error: true
  - id: fin
    type: end
""", fichiers={"enfant.yaml": ENFANT_KO})
        self.assertEqual(m.ctx.get("appel", {}).get("status"), "error")
        self.assertIn("fin", etapes_demarrees(ev))



if __name__ == "__main__":
    unittest.main()
