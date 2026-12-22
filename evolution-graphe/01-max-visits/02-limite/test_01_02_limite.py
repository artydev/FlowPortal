import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class Limite(Base):

    YAML = """
name: limite
steps:
  - id: a
    type: transform
    expression: "'x'"
    max_visits: 3
    next: a
"""

    def test_trois_passages_puis_erreur(self):
        """l'étape s'exécute 3 fois puis le workflow s'arrête en erreur"""
        m, ev, _ = lancer(self.YAML)
        self.assertEqual(etapes_demarrees(ev).count("a"), 3)
        self.assertIn("workflow_error", types_evenements(ev))

    def test_message_nomme_l_etape(self):
        """le message d'erreur cite l'étape et max_visits"""
        m, ev, _ = lancer(self.YAML)
        msgs = " ".join(str(e.get("message", "")) for e in ev if e.get("type") == "workflow_error")
        self.assertIn("max_visits", msgs)
        self.assertIn("a", msgs)



if __name__ == "__main__":
    unittest.main()
