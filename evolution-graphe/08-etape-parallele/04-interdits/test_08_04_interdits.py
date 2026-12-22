import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


def wf(branches):
    return f"name: p\nsteps:\n  - id: c\n    type: parallel\n    branches:\n{branches}\n"


class Interdits(unittest.TestCase):

    def test_valide(self):
        """des branches autorisées ne donnent pas d'erreur"""
        self.assertEqual(erreurs(wf("      a: {type: transform, expression: \"'x'\"}")), [])

    def test_types_interdits(self):
        """human_approval, user_input, agent et parallel sont refusés"""
        for t in ("human_approval", "user_input", "agent", "parallel"):
            with self.subTest(type=t):
                self.assertTrue([m for m in erreurs(wf(f"      a: {{type: {t}}}")) if t in m and "branche" in m])

    def test_branches_vides(self):
        """branches vide est une erreur"""
        self.assertTrue([m for m in erreurs("name: p\nsteps:\n  - id: c\n    type: parallel\n    branches: {}\n")
                         if "branches" in m])



if __name__ == "__main__":
    unittest.main()
