import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class CheminsImbriques(unittest.TestCase):

    def setUp(self):
        from engine import resolve
        self.resolve = resolve
        self.ctx = {"a": {"output": "x", "returncode": 0,
                          "data": {"urgence": 4, "tags": ["p1", "p2"], "vide": None}}}

    def test_un_niveau_inchange(self):
        """{{a}} et {{a.returncode}} se comportent comme avant"""
        self.assertEqual(self.resolve("{{a}}", self.ctx), "x")
        self.assertEqual(self.resolve("{{a.returncode}}", self.ctx), "0")

    def test_champ_imbrique(self):
        """{{a.data.urgence}} lit un champ imbriqué"""
        self.assertEqual(self.resolve("{{a.data.urgence}}", self.ctx), "4")

    def test_index_de_liste(self):
        """{{a.data.tags.1}} lit un élément de liste"""
        self.assertEqual(self.resolve("{{a.data.tags.1}}", self.ctx), "p2")

    def test_chemin_absent_donne_chaine_vide(self):
        """un chemin absent donne une chaîne vide"""
        self.assertEqual(self.resolve("{{a.data.absent.x}}", self.ctx), "")
        self.assertEqual(self.resolve("{{a.data.tags.9}}", self.ctx), "")

    def test_valeur_non_scalaire_en_json(self):
        """un dict ou une liste est rendu en JSON"""
        r = self.resolve("{{a.data.tags}}", self.ctx)
        self.assertTrue(r.startswith("["), f"À FAIRE : JSON attendu, reçu {r!r}")
        self.assertEqual(json.loads(r), ["p1", "p2"])



if __name__ == "__main__":
    unittest.main()
