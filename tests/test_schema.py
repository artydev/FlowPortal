"""Tests unitaires de schema : le validateur des workflows."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import schema  # noqa: E402


def errors(issues):
    return [m for lvl, _, m in issues if lvl == "error"]


class CheckValidTests(unittest.TestCase):

    def test_all_project_workflows_are_valid(self):
        for p in sorted(Path(ROOT, "workflows").glob("*.yaml")):
            with self.subTest(workflow=p.name):
                issues = schema.check(p.read_text(encoding="utf-8"))
                self.assertEqual(errors(issues), [], f"erreurs dans {p.name} : {issues}")


class CheckErrorDetectionTests(unittest.TestCase):

    def test_unknown_node_type_is_error(self):
        text = "name: t\nsteps:\n  - id: a\n    type: inexistant\n"
        self.assertTrue(errors(schema.check(text)))

    def test_duplicate_id_is_error(self):
        text = ("name: t\nsteps:\n"
                "  - id: a\n    type: log\n    message: x\n"
                "  - id: a\n    type: log\n    message: y\n")
        self.assertTrue(errors(schema.check(text)))

    def test_missing_steps_is_error(self):
        self.assertTrue(errors(schema.check("name: t\n")))

    def test_invalid_yaml_is_error(self):
        self.assertTrue(errors(schema.check("steps: [\n  - id: a\n   type: log")))

    def test_unknown_top_key_is_warn(self):
        text = "name: t\nfoo: 1\nsteps:\n  - id: a\n    type: log\n    message: x\n"
        issues = schema.check(text)
        self.assertTrue(any(lvl == "warn" for lvl, _, _ in issues))

    def test_category_is_known_key_and_must_be_text(self):
        step = "steps:\n  - id: a\n    type: log\n    message: x\n"
        self.assertEqual(schema.check("name: t\ncategory: Démo\n" + step), [])
        self.assertTrue(errors(schema.check("name: t\ncategory: [a, b]\n" + step)))

    def test_unknown_reference_is_detected(self):
        text = ("name: t\nsteps:\n"
                "  - id: a\n    type: log\n    message: '{{ref_inconnue.output}}'\n")
        self.assertTrue(schema.check(text))

    def test_known_inputs_are_allowed(self):
        text = ("name: t\ninputs:\n  projet: tmp/x\nsteps:\n"
                "  - id: a\n    type: file_write\n    path: '{{projet}}/f'\n    content: c\n")
        self.assertEqual(errors(schema.check(text)), [])


class JsonSchemaTests(unittest.TestCase):

    def test_json_schema_contains_steps(self):
        s = schema.json_schema()
        if isinstance(s, str):
            s = json.loads(s)
        props = s.get("properties", {})
        self.assertIn("steps", props)
        self.assertIn("name", props)
        self.assertIn("category", props)


def warnings(issues):
    return [m for lvl, _, m in issues if lvl == "warn"]


class MaxVisitsTests(unittest.TestCase):
    """max_visits, on_max_visits et boucles sans limite (evolution-graphe, étape 01)."""

    @staticmethod
    def _check(extra):
        return schema.check("name: t\nsteps:\n  - id: a\n    type: log\n    message: x\n" + extra
                            + "  - id: fin\n    type: end\n")

    def test_valide(self):
        self.assertEqual(self._check("    max_visits: 3\n    on_max_visits: fin\n"), [])

    def test_valeur_invalide_est_une_erreur_sur_sa_ligne(self):
        for value in ("0", "-2", "trois", "2.5", "true", "null", "[3]"):
            with self.subTest(value=value):
                level, line, msg = self._check(f"    max_visits: {value}\n")[0]
                self.assertEqual((level, line), ("error", 6))
                self.assertIn("max_visits", msg)

    def test_cible_inconnue_ou_soi_meme_est_une_erreur(self):
        self.assertTrue(errors(self._check("    max_visits: 3\n    on_max_visits: fim\n")))
        self.assertTrue(errors(self._check("    max_visits: 3\n    on_max_visits: a\n")))

    def test_on_max_visits_seul_est_un_avertissement(self):
        issues = self._check("    on_max_visits: fin\n")
        self.assertEqual(errors(issues), [])
        self.assertEqual(len(warnings(issues)), 1)

    def test_schema_json(self):
        for variant in schema.json_schema()["properties"]["steps"]["items"]["oneOf"]:
            self.assertEqual(variant["properties"]["max_visits"]["type"], "integer")
            self.assertIn("on_max_visits", variant["properties"])


if __name__ == "__main__":
    unittest.main()
