import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class Consigne(unittest.TestCase):

    def setUp(self):
        self.consigne = exiger("sortie_structuree", "consigne")
        self.schema = {"type": "object", "required": ["urgence"],
                       "properties": {"urgence": {"type": "integer"}}}

    def test_contient_prompt_et_schema(self):
        """la consigne garde le prompt et contient le schéma"""
        t = self.consigne("Classe ce ticket", self.schema)
        self.assertTrue(t.startswith("Classe ce ticket"))
        self.assertIn('"urgence"', t)
        self.assertIn("JSON", t)

    def test_rappel_des_erreurs(self):
        """en relance, les erreurs précédentes sont rappelées"""
        t = self.consigne("Classe", self.schema, erreurs=["urgence : champ obligatoire"])
        self.assertIn("urgence : champ obligatoire", t)



if __name__ == "__main__":
    unittest.main()
