"""sortie_structuree.py et mot-clé output_schema de l'étape agent."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import sortie_structuree as ss  # noqa: E402


class ValiderTests(unittest.TestCase):
    SCHEMA = {
        "type": "object",
        "required": ["categorie", "urgence"],
        "properties": {
            "categorie": {"enum": ["bug", "demande", "question"]},
            "urgence": {"type": "integer", "minimum": 1, "maximum": 5},
            "score": {"type": "number"},
            "tags": {"type": "array", "items": {"type": "string"}},
            "auteur": {"type": "object", "required": ["nom"], "properties": {"nom": {"type": "string"}}},
        },
    }

    def _erreurs(self, **champs):
        return ss.valider({"categorie": "bug", "urgence": 2, **champs}, self.SCHEMA)

    def test_objet_conforme(self):
        self.assertEqual(self._erreurs(tags=["ui"], auteur={"nom": "Ada"}, score=3, inconnu=None), [])

    def test_champ_obligatoire(self):
        self.assertEqual(ss.valider({"categorie": "bug"}, self.SCHEMA), ["urgence : champ obligatoire manquant"])
        self.assertEqual(self._erreurs(auteur={}), ["auteur.nom : champ obligatoire manquant"])

    def test_enum_et_bornes(self):
        self.assertIn('categorie : "autre" hors de la liste', self._erreurs(categorie="autre")[0])
        self.assertEqual(self._erreurs(urgence=7), ["urgence : 7 > maximum 5"])
        self.assertEqual(self._erreurs(urgence=0), ["urgence : 0 < minimum 1"])

    def test_types_stricts(self):
        for valeur in (True, 3.5, "3", None):
            self.assertEqual(len(self._erreurs(urgence=valeur)), 1, valeur)
        self.assertTrue(self._erreurs(score=True))

    def test_enum_ne_confond_pas_true_et_1(self):
        self.assertTrue(ss.valider(True, {"enum": [1, 2]}))
        self.assertTrue(ss.valider(0, {"enum": [False]}))

    def test_chemin_dans_une_liste(self):
        self.assertEqual(self._erreurs(tags=["ok", 1]), ["tags[1] : 1 n'est pas un texte (string)"])

    def test_racine_qui_n_est_pas_un_objet(self):
        self.assertEqual(ss.valider([1], self.SCHEMA), ["réponse : [1] n'est pas un objet (object)"])


if __name__ == "__main__":
    unittest.main()
