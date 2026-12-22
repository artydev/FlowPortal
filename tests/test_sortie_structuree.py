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


class ExtraireJsonTests(unittest.TestCase):

    def _cas(self, attendu, *textes):
        for texte in textes:
            with self.subTest(texte=texte):
                self.assertEqual(ss.extraire_json(texte), attendu)

    def test_objet_seul_en_bloc_ou_dans_une_phrase(self):
        self._cas({"a": 1}, ' {"a": 1}\n', 'Voici :\n```json\n{"a": 1}\n```\nVoilà.', '```\n{"a": 1}\n```',
                  '```JSON\r\n{"a": 1}\r\n```', 'Réponse {"a": 1}.', '```json {"a": 1} ```')

    def test_le_dernier_gagne(self):
        self._cas({"a": 9}, '```json\n{"a": 1}\n```\ncorrection\n```json\n{"a": 9}\n```', '{"a": 1} puis {"a": 9}')

    def test_bloc_d_un_autre_langage_ignore(self):
        self._cas({"a": 1}, '```json\n{"a": 1}\n```\n```python\nx = {}\n```')

    def test_accolades_et_clotures_dans_une_chaine(self):
        self._cas({"a": '} { \\" ```'}, 'ok {"a": "} { \\\\\\" ```"} fin')
        self._cas({"a": "```"}, '```json\n{"a": "```"}\n```')

    def test_accolades_qui_ne_sont_pas_du_json(self):
        self._cas({"a": 1}, 'remplace {nom} : {"a": 1} ou {autre}')

    def test_reponse_coupee_ou_mal_ecrite(self):
        # ni l'objet imbriqué, ni la version précédente : il faut redemander
        self._cas(None, '{"urgence": 4, "auteur": {"nom": "Ada"}', '```json\n{"a": 1}\n```\n```json\n{"a": 9,}\n```',
                  '```json\n{"a": 1}\n```\n```json\n{"a": ', '{"x": {"a": 1}, y}')

    def test_rien_de_lisible(self):
        self._cas(None, "", None, "pas de json", "{}}{", '{"a": NaN}', "[" * 200000)

    def test_bloc_non_referme_mais_complet(self):
        self._cas({"a": 1}, '```json\n{"a": 1}')


class ConsigneTests(unittest.TestCase):
    SCHEMA = {"type": "object", "properties": {"catégorie": {"enum": ["été"]}}}

    def test_prompt_puis_schema(self):
        t = ss.consigne("Classe ce ticket", self.SCHEMA)
        self.assertTrue(t.startswith("Classe ce ticket\n\n"))
        self.assertEqual(ss.extraire_json(t), self.SCHEMA)       # le schéma y figure en entier, accents lisibles
        self.assertIn("catégorie", t)
        self.assertNotIn("précédente", t)

    def test_relance_rappelle_les_erreurs(self):
        t = ss.consigne("Classe", self.SCHEMA, ["urgence : 7 > maximum 5", "x : champ obligatoire manquant"])
        self.assertIn("- urgence : 7 > maximum 5\n- x : champ obligatoire manquant", t)
        self.assertIn("ne le refais pas", t)


if __name__ == "__main__":
    unittest.main()
