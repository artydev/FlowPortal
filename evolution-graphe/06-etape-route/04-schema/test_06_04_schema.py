import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


BASE = """
name: s
steps:
  - id: r
    type: route
    question: "?"
{extra}
  - id: a
    type: end
"""


class Schema(unittest.TestCase):

    def test_valide(self):
        """une route correcte ne donne pas d'erreur"""
        y = BASE.replace("{extra}", "    choices: {a: \"fin\"}\n    default: a")
        self.assertEqual(erreurs(y), [])

    def test_choix_inexistant(self):
        """un choix qui n'est pas une étape est une erreur"""
        y = BASE.replace("{extra}", "    choices: {a: \"x\", zz: \"y\"}\n    default: a")
        self.assertTrue([m for m in erreurs(y) if "zz" in m])

    def test_choices_vide(self):
        """choices vide est une erreur"""
        y = BASE.replace("{extra}", "    choices: {}\n    default: a")
        self.assertTrue([m for m in erreurs(y) if "choices" in m])

    def test_default_inexistant(self):
        """default inexistant est une erreur"""
        y = BASE.replace("{extra}", "    choices: {a: \"x\"}\n    default: nulle_part")
        self.assertTrue([m for m in erreurs(y) if "nulle_part" in m])



if __name__ == "__main__":
    unittest.main()
