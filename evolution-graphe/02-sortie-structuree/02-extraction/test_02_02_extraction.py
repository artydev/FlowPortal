import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class Extraction(unittest.TestCase):

    def setUp(self):
        self.extraire = exiger("sortie_structuree", "extraire_json")

    def test_json_brut(self):
        """un JSON seul est lu tel quel"""
        self.assertEqual(self.extraire('{"a": 1}'), {"a": 1})

    def test_bloc_markdown(self):
        """un bloc ```json est extrait"""
        self.assertEqual(self.extraire('Voici :\n```json\n{"a": 2}\n```\nVoilà.'), {"a": 2})

    def test_texte_autour(self):
        """un objet entouré de texte est trouvé"""
        self.assertEqual(self.extraire('Ma réponse est {"a": {"b": 3}} fin.'), {"a": {"b": 3}})

    def test_dernier_bloc(self):
        """avec plusieurs blocs, le dernier gagne"""
        t = '```json\n{"a": 1}\n```\ncorrection :\n```json\n{"a": 9}\n```'
        self.assertEqual(self.extraire(t), {"a": 9})

    def test_rien(self):
        """sans JSON, renvoie None"""
        self.assertIsNone(self.extraire("pas de json ici"))



if __name__ == "__main__":
    unittest.main()
