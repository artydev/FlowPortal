import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


BASE = """
name: s
steps:
  - id: analyse
    type: agent
    prompt: "x"
    output_schema:
{schema}
"""


class Schema(unittest.TestCase):

    def test_cle_connue(self):
        """output_schema n'est pas signalé comme clé inconnue"""
        y = BASE.replace("{schema}", "      type: object")
        self.assertFalse([m for m in avertissements(y) if "output_schema" in m])

    def test_type_inconnu(self):
        """un type inconnu dans le schéma est une erreur"""
        y = BASE.replace("{schema}", "      type: entier")
        self.assertTrue([m for m in erreurs(y) if "entier" in m])

    def test_required_pas_une_liste(self):
        """required doit être une liste"""
        y = BASE.replace("{schema}", "      type: object\n      required: urgence")
        self.assertTrue([m for m in erreurs(y) if "required" in m])



if __name__ == "__main__":
    unittest.main()
