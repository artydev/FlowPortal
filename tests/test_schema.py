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

    # ── boucles ───────────────────────────────────────────────────────────────
    BOUCLE = """name: t
steps:
  - id: tester
    type: log
    message: x
{tester}
    next_if:
      - when: {{"==": [{{"var": "tester.output"}}, "ok"]}}
        goto: fin
  - id: corriger
    type: agent
    prompt: corrige
{corriger}
    next: tester
  - id: abandon
    type: log
    message: abandon
{abandon}
  - id: fin
    type: end
"""

    def _boucle(self, tester="", corriger="", abandon=""):
        text = self.BOUCLE.format(tester=tester, corriger=corriger, abandon=abandon)
        issues = schema.check(text)
        self.assertEqual(errors(issues), [])
        return [m for m in warnings(issues) if "cycle" in m]

    def test_agent_dans_un_cycle_sans_limite(self):
        msg, = self._boucle()
        self.assertIn("« corriger »", msg)
        self.assertIn("tester, corriger", msg)

    def test_limite_sur_n_importe_quelle_etape_du_cycle(self):
        self.assertEqual(self._boucle(corriger="    max_visits: 3"), [])
        self.assertEqual(self._boucle(tester="    max_visits: 3"), [])

    def test_sortie_de_secours_qui_relance_la_boucle(self):
        # tester est borné, mais sa sortie de secours repasse par l'agent : la boucle reste sans limite
        self.assertEqual(len(self._boucle(tester="    max_visits: 3\n    on_max_visits: corriger")), 1)

    def test_refus_humain_qui_revient_a_l_agent(self):
        text = ("name: t\nsteps:\n  - id: a\n    type: agent\n    prompt: x\n"
                "  - id: porte\n    type: human_approval\n    message: ok ?\n"
                "    on_approve: fin\n    on_reject: a\n  - id: fin\n    type: end\n")
        self.assertEqual(len([m for m in warnings(schema.check(text)) if "cycle" in m]), 1)

    def test_aretes_et_cycles(self):
        steps = [{"id": "a", "type": "log", "next_if": [{"when": True, "goto": "c"}]},
                 {"id": "b", "type": "log", "next": "a", "max_visits": 2, "on_max_visits": "d"},
                 {"id": "c", "type": "human_approval", "on_approve": "d", "on_reject": "a"},
                 {"id": "d", "type": "end"}]
        self.assertEqual([(e["from"], e["to"], e["kind"]) for e in schema.aretes(steps)], [
            ("a", "c", "condition"), ("a", "b", "sequence"), ("b", "d", "max_visits"), ("b", "a", "next"),
            ("c", "d", "approve"), ("c", "a", "reject")])
        self.assertEqual(schema.cycles(steps), [["a", "b", "c"]])
        self.assertEqual(schema.cycles_sans_limite(steps), [["a", "c"]])


class OutputSchemaTests(unittest.TestCase):

    def _check(self, *lignes):
        text = "name: t\nsteps:\n  - id: a\n    type: agent\n    prompt: x\n    output_schema:\n"
        return schema.check(text + "".join(f"      {ligne}\n" for ligne in lignes))

    def test_schema_correct(self):
        self.assertEqual(self._check(
            "type: object", "description: le tri", "required: [urgence]", "properties:",
            "  urgence: {type: integer, minimum: 1, maximum: 5}",
            "  tags: {type: array, items: {enum: [ui, api]}}"), [])

    def test_erreurs(self):
        for attendu, lignes in {
            "un schéma doit être un dictionnaire": [""],
            "output_schema : type « entier » non géré": ["type: entier"],
            "la réponse est toujours un objet": ["type: array"],
            "« required » doit être une liste": ["required: urgence"],
            "« properties » doit être un dictionnaire": ["properties: [a]"],
            "output_schema.a : un schéma doit être un dictionnaire": ["properties: {a: string}"],
            "output_schema.a.b[] : type « texte »": [
                "properties: {a: {properties: {b: {items: {type: texte}}}}}"],
            "« enum » doit être une liste": ["properties: {a: {enum: []}}"],
            'la valeur "x" n\'est pas un entier': ["properties: {a: {type: integer, enum: [1, x]}}"],
            "mettez une date entre guillemets": ["properties: {a: {enum: [2026-01-01]}}"],
            "« minimum: haut » doit être un nombre": ["properties: {a: {minimum: haut}}"],
            "« minimum: 5 » dépasse « maximum: 1 »": ["properties: {a: {minimum: 5, maximum: 1}}"],
            "le nom de champ « False » doit être un texte": ["properties: {no: {type: integer}}"],
        }.items():
            with self.subTest(lignes=lignes):
                trouves = [(lvl, line) for lvl, line, m in self._check(*lignes) if attendu in m]
                self.assertEqual(trouves, [("error", 6)])

    def test_avertissements(self):
        for attendu, ligne in {
            "« pattern » n'est pas géré": "properties: {a: {pattern: x}}",
            "« required » cite « urgense »": "{required: [urgense], properties: {urgence: {type: integer}}}",
            "« enum » contient true ou false": "properties: {a: {enum: [yes, no]}}",
        }.items():
            with self.subTest(ligne=ligne):
                issues = self._check(ligne)
                self.assertEqual(errors(issues), [])
                self.assertIn(attendu, warnings(issues)[0])

    def test_reserve_a_l_etape_agent(self):
        text = "name: t\nsteps:\n  - id: a\n    type: log\n    message: x\n    output_schema: {type: entier}\n"
        self.assertEqual(errors(schema.check(text)), [])
        self.assertIn("inconnue", warnings(schema.check(text))[0])

    def test_message_pour_les_non_techniciens(self):
        import friendly
        (_, _, message), = self._check("type: entier")
        self.assertIn("format de réponse", friendly.friendly_problem(message))


if __name__ == "__main__":
    unittest.main()
