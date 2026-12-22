import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


SCHEMA = {
    "type": "object",
    "required": ["categorie", "urgence"],
    "properties": {
        "categorie": {"enum": ["bug", "demande", "question"]},
        "urgence": {"type": "integer", "minimum": 1, "maximum": 5},
        "tags": {"type": "array", "items": {"type": "string"}},
        "auteur": {"type": "object", "properties": {"nom": {"type": "string"}}},
    },
}


class Validation(unittest.TestCase):

    def setUp(self):
        self.valider = exiger("sortie_structuree", "valider")

    def test_valide(self):
        """un objet conforme ne donne aucune erreur"""
        self.assertEqual(self.valider({"categorie": "bug", "urgence": 4, "tags": ["ui"]}, SCHEMA), [])

    def test_champ_obligatoire(self):
        """un champ required manquant est signalé"""
        e = self.valider({"categorie": "bug"}, SCHEMA)
        self.assertTrue(e and "urgence" in " ".join(e))

    def test_enum(self):
        """une valeur hors enum est signalée"""
        self.assertTrue(self.valider({"categorie": "autre", "urgence": 1}, SCHEMA))

    def test_bornes(self):
        """minimum et maximum sont contrôlés"""
        self.assertTrue(self.valider({"categorie": "bug", "urgence": 7}, SCHEMA))
        self.assertTrue(self.valider({"categorie": "bug", "urgence": 0}, SCHEMA))

    def test_types(self):
        """un booléen ou un décimal n'est pas un entier"""
        self.assertTrue(self.valider({"categorie": "bug", "urgence": True}, SCHEMA))
        self.assertTrue(self.valider({"categorie": "bug", "urgence": 3.5}, SCHEMA))

    def test_items_et_imbrication(self):
        """items des listes et objets imbriqués sont contrôlés"""
        self.assertTrue(self.valider({"categorie": "bug", "urgence": 2, "tags": [1]}, SCHEMA))
        self.assertTrue(self.valider({"categorie": "bug", "urgence": 2, "auteur": {"nom": 3}}, SCHEMA))



if __name__ == "__main__":
    unittest.main()
