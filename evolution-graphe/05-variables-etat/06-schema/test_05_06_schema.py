import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


def wf(state, steps="  - id: a\n    type: transform\n    expression: \"'x'\"\n"):
    return f"name: s\nstate:\n{state}\nsteps:\n{steps}"


class Schema(unittest.TestCase):

    def test_valide(self):
        """un état correct ne donne ni erreur ni clé inconnue"""
        y = wf("  v: {type: list, reduce: append}",
               "  - id: a\n    type: transform\n    expression: \"'x'\"\n    set: {v: \"1\"}\n")
        self.assertEqual(erreurs(y), [])
        self.assertFalse([m for m in avertissements(y) if "state" in m or "set" in m])

    def test_variable_non_declaree(self):
        """set: vers une variable inconnue est une erreur"""
        y = wf("  v: {type: list}",
               "  - id: a\n    type: transform\n    expression: \"'x'\"\n    set: {w: \"1\"}\n")
        self.assertTrue([m for m in erreurs(y) if "« w »" in m])

    def test_reduce_inconnu(self):
        """une règle de fusion inconnue est une erreur"""
        self.assertTrue(erreurs(wf("  v: {type: list, reduce: empiler}")))

    def test_add_sur_liste(self):
        """add sur une liste est une erreur"""
        self.assertTrue(erreurs(wf("  v: {type: list, reduce: add}")))

    def test_etape_nommee_state(self):
        """une étape d'id state est une erreur"""
        y = wf("  v: {type: list}", "  - id: state\n    type: transform\n    expression: \"'x'\"\n")
        self.assertTrue([m for m in erreurs(y) if "state" in m])



if __name__ == "__main__":
    unittest.main()
