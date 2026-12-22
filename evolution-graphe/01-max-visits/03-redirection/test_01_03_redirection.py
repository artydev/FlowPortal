import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class Redirection(Base):

    YAML = """
name: secours
steps:
  - id: a
    type: transform
    expression: "'x'"
    max_visits: 2
    on_max_visits: secours
    next: a
  - id: secours
    type: log
    message: "abandon"
  - id: fin
    type: end
    message: "ok"
"""

    def test_va_vers_secours(self):
        """le passage de trop mène à on_max_visits"""
        m, ev, _ = lancer(self.YAML)
        self.assertEqual(etapes_demarrees(ev)[:5], ["a", "a", "secours", "fin"])
        self.assertTrue("workflow_done" in types_evenements(ev))

    def test_pas_d_erreur(self):
        """aucune workflow_error quand on_max_visits est défini"""
        m, ev, _ = lancer(self.YAML)
        self.assertFalse("workflow_error" in types_evenements(ev), "workflow_error émis")



if __name__ == "__main__":
    unittest.main()
