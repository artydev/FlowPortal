import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


BASE = """
name: s
steps:
  - id: a
    type: transform
    expression: "'x'"
{extra}
  - id: fin
    type: end
"""


class Schema(unittest.TestCase):

    def test_cles_declarees(self):
        """COMMON_KEYS contient max_visits et on_max_visits"""
        import schema
        self.assertIn("max_visits", schema.COMMON_KEYS)
        self.assertIn("on_max_visits", schema.COMMON_KEYS)

    def test_pas_d_avertissement_cle_inconnue(self):
        """max_visits n'est plus signalé comme clé inconnue"""
        y = BASE.format(extra="    max_visits: 3\n    on_max_visits: fin")
        self.assertFalse([m for m in avertissements(y) if "max_visits" in m])
        self.assertEqual(erreurs(y), [])

    def test_valeur_invalide(self):
        """max_visits doit être un entier >= 1"""
        for v in ("0", "-2", "trois"):
            with self.subTest(v=v):
                self.assertTrue(erreurs(BASE.format(extra=f"    max_visits: {v}")))

    def test_cible_inexistante(self):
        """on_max_visits vers une étape inconnue est une erreur"""
        y = BASE.format(extra="    max_visits: 3\n    on_max_visits: nulle_part")
        self.assertTrue([m for m in erreurs(y) if "nulle_part" in m])

    def test_on_max_visits_seul(self):
        """on_max_visits sans max_visits donne un avertissement"""
        y = BASE.format(extra="    on_max_visits: fin")
        self.assertTrue([m for m in avertissements(y) if "max_visits" in m and "inconnue" not in m])



if __name__ == "__main__":
    unittest.main()
