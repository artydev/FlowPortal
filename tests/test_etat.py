"""etat.py et mots-clés `state:` / `set:` : variables d'état d'un workflow."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import engine  # noqa: E402
import etat  # noqa: E402
import schema  # noqa: E402


def lancer(yaml_text, **options):
    """(moteur, événements, résultat) d'un workflow donné en texte."""
    evenements = []
    with tempfile.TemporaryDirectory() as dossier:
        fichier = Path(dossier) / "wf.yaml"
        fichier.write_text(yaml_text, encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            moteur = engine.WorkflowEngine(str(fichier), event_callback=evenements.append, **options)
            resultat = moteur.run()
    return moteur, evenements, resultat


def erreurs(yaml_text):
    return [m for niveau, _, m in schema.check(yaml_text) if niveau == "error"]


def avertissements(yaml_text):
    return [m for niveau, _, m in schema.check(yaml_text) if niveau == "warn"]


ETAPE = "steps:\n  - id: a\n    type: log\n    message: x\n"


class DeclarationTests(unittest.TestCase):
    """05.01 : valeurs de départ."""

    def test_valeur_de_depart_de_chaque_type(self):
        m, _, r = lancer("""
name: d
state:
  l: {type: list}
  d: {type: dict}
  i: {type: integer}
  n: {type: number}
  s: {type: string}
  b: {type: boolean}
""" + ETAPE)
        self.assertEqual(r["status"], "done")
        self.assertEqual(m.ctx["state"], {"l": [], "d": {}, "i": 0, "n": 0, "s": "", "b": False})

    def test_default_converti_et_copie(self):
        declarations = {"l": {"type": "list", "default": [1]}, "n": {"type": "integer", "default": "3"}}
        etat_initial = etat.valeurs_initiales(declarations)
        etat_initial["l"].append(2)
        self.assertEqual((etat_initial["n"], declarations["l"]["default"]), (3, [1]))
        etat.valeurs_initiales({"l": {"type": "list"}})["l"].append(1)
        self.assertEqual(etat.TYPES["list"], [])

    def test_sans_bloc_state_rien_ne_change(self):
        """Une étape nommée « state » reste permise dans un workflow sans variables d'état."""
        m, _, r = lancer("name: x\nsteps:\n  - id: state\n    type: transform\n    expression: \"'v'\"\n"
                         "  - id: fin\n    type: end\n    message: '{{state.output}}'\n")
        self.assertEqual((r["status"], r["message"]), ("done", "v"))

    def test_etape_nommee_state_refusee(self):
        y = "name: x\nstate:\n  v: {type: list}\nsteps:\n  - id: state\n    type: log\n    message: x\n"
        self.assertTrue([m for m in erreurs(y) if "réservé" in m])


class ConversionTests(unittest.TestCase):
    """05.02 : conversion vers le type déclaré."""

    def test_valeurs_acceptees(self):
        for valeur, type_, attendu in [
            ("42", "integer", 42), (" 42\n", "integer", 42), ("42.0", "integer", 42), (7.0, "integer", 7),
            ("12345678901234567890", "integer", 12345678901234567890),
            ("3.5", "number", 3.5), ("3", "number", 3), (2, "number", 2),
            ("True", "boolean", True), ("false", "boolean", False), (0, "boolean", False), ("1", "boolean", True),
            (3, "string", "3"), (["é"], "string", '["é"]'), ('["a", 1]', "list", ["a", 1]), ((1, 2), "list", [1, 2]),
            ('{"a": 1}', "dict", {"a": 1}), ({1: "x"}, "dict", {"1": "x"}),
        ]:
            with self.subTest(valeur=valeur, type=type_):
                obtenu = etat.convertir(valeur, type_)
                self.assertEqual((obtenu, type(obtenu)), (attendu, type(attendu)))

    def test_valeurs_refusees(self):
        for valeur, type_ in [("abc", "integer"), ("3.5", "integer"), ("", "integer"), (True, "integer"),
                              ("nan", "number"), ("inf", "number"), ("3,5", "number"), (None, "number"),
                              ("oui", "boolean"), (2, "boolean"), ("", "boolean"), ([], "boolean"),
                              ("a, b", "list"), ({}, "list"), ("[1]", "dict"), ("", "dict")]:
            with self.subTest(valeur=valeur, type=type_), self.assertRaisesRegex(ValueError, "n'est pas un"):
                etat.convertir(valeur, type_)


SET = """
name: s
state:
  n: {type: integer, default: 1}
  s: {type: string, default: avant}
steps:
  - id: a
    type: python
    code: |
      print("abc")
      raise SystemExit(CODE)
    set: {s: "après", n: "VALEUR"}
  - id: fin
    type: end
    message: "{{state.s}} {{state.n}}"
"""


class SetTests(unittest.TestCase):
    """05.02 : application de set: après l'étape."""

    def lancer(self, valeur, code=0, tolere=False):
        y = SET.replace("VALEUR", valeur).replace("CODE", str(code))
        return lancer(y.replace("type: python", "type: python\n    continue_on_error: true") if tolere else y)

    def test_applique_apres_l_etape(self):
        _, _, r = self.lancer("{{a.returncode}}")
        self.assertEqual(r["message"], "après 0")

    def test_etape_en_erreur(self):
        """Sans continue_on_error l'état ne change pas ; avec, il est mis à jour."""
        m, _, r = self.lancer("{{a.returncode}}", code=3)
        self.assertEqual((r["status"], m.ctx["state"]), ("error", {"n": 1, "s": "avant"}))
        _, _, r = self.lancer("{{a.returncode}}", code=3, tolere=True)
        self.assertEqual(r["message"], "après 3")

    def test_valeur_impossible_arrete_le_workflow(self):
        """L'étape est en erreur, et aucune variable du bloc n'est modifiée."""
        m, ev, r = self.lancer("{{a.output}}")
        self.assertEqual((r["status"], r["step_id"], m.ctx["state"]), ("error", "a", {"n": 1, "s": "avant"}))
        self.assertIn("set, variable « n » : « abc", r["message"])
        self.assertEqual([e["type"] for e in ev if e.get("step_id") == "a"][-1], "step_error")
        self.assertNotIn("step_done", [e["type"] for e in ev])
        self.assertEqual((m.ctx["a"]["status"], m.ctx["a"]["returncode"]), ("error", 0))

    def test_valeur_impossible_toleree(self):
        m, ev, r = self.lancer("{{a.output}}", tolere=True)
        self.assertEqual((r["status"], r["message"]), ("done", "avant 1"))
        self.assertEqual(m.ctx["a"]["status"], "ok")
        self.assertTrue([e for e in ev if e["type"] == "workflow_warning" and "variables inchangées" in e["message"]])

    def test_valeurs_calculees_sur_l_etat_d_avant(self):
        """L'ordre des lignes de set: ne compte pas : on peut échanger deux variables."""
        m, _, _ = lancer("""
name: echange
state:
  x: {type: string, default: un}
  y: {type: string, default: deux}
steps:
  - id: a
    type: log
    message: x
    set: {x: "{{state.y}}", y: "{{state.x}}"}
""")
        self.assertEqual(m.ctx["state"], {"x": "deux", "y": "un"})

    def test_gabarit_seul_garde_son_type(self):
        m, _, _ = lancer("""
name: t
state:
  tags: {type: list}
  infos: {type: dict}
  texte: {type: string}
steps:
  - id: a
    type: transform
    expression: "{'tags': ['x', 'y'], 'n': 2}"
    set:
      tags: "{{a.value.tags}}"
      infos: {nombre: "{{a.value.n}}", texte: "n={{a.value.n}}"}
      texte: "{{a.value.n}}{{a.value.n}}"
""")
        self.assertEqual(m.ctx["state"], {"tags": ["x", "y"], "infos": {"nombre": 2, "texte": "n=2"}, "texte": "22"})
        self.assertIsNot(m.ctx["state"]["tags"], m.ctx["a"]["value"]["tags"])

    def test_set_sur_end_lu_par_le_parent(self):
        """Les variables d'un sous-workflow se lisent avec {{appel.steps.state.nom}}, set: de l'étape end compris."""
        with tempfile.TemporaryDirectory() as dossier:
            (Path(dossier) / "e.yaml").write_text(
                "name: e\nstate:\n  v: {type: string}\nsteps:\n  - id: fin\n    type: end\n    message: m\n"
                "    set: {v: 'vu {{fin.output}}'}\n", encoding="utf-8")
            parent = Path(dossier) / "p.yaml"
            parent.write_text("name: p\nsteps:\n  - id: appel\n    type: workflow\n    path: e.yaml\n"
                              "  - id: fin\n    type: end\n    message: '{{appel.steps.state.v}}'\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(engine.WorkflowEngine(str(parent)).run()["message"], "vu m")


class ReglesTests(unittest.TestCase):
    """05.03 : append, add et merge."""

    def fusionner(self, ancienne, valeur, type_, regle):
        return etat.fusionner(ancienne, valeur, {"type": type_, "reduce": regle})

    def test_append_ajoute_un_element(self):
        avant = ["a"]
        self.assertEqual(self.fusionner(avant, "b", "list", "append"), ["a", "b"])
        self.assertEqual(self.fusionner(avant, ["b", "c"], "list", "append"), ["a", ["b", "c"]])
        self.assertEqual(self.fusionner(avant, {"n": 1}, "list", "append"), ["a", {"n": 1}])
        self.assertEqual(avant, ["a"])

    def test_add(self):
        self.assertEqual(self.fusionner(2, "5", "integer", "add"), 7)
        self.assertEqual(self.fusionner(2, -0.5, "number", "add"), 1.5)
        with self.assertRaises(ValueError):
            self.fusionner(2, "x", "integer", "add")

    def test_merge(self):
        avant = {"os": "linux", "disque": {"c": 1}}
        self.assertEqual(self.fusionner(avant, '{"ram": 16, "disque": {"d": 2}}', "dict", "merge"),
                         {"os": "linux", "ram": 16, "disque": {"d": 2}})
        self.assertEqual(avant, {"os": "linux", "disque": {"c": 1}})
        with self.assertRaises(ValueError):
            self.fusionner(avant, "[1]", "dict", "merge")

    def test_replace_par_defaut(self):
        self.assertEqual(etat.fusionner(["a"], ["b"], {"type": "list"}), ["b"])


class RegleJsonLogicTests(unittest.TestCase):
    """05.04 : valeur de set: calculée par une règle JsonLogic."""

    def lancer(self, declaration, valeur):
        m, _, r = lancer("name: j\nstate:\n  v: " + declaration + "\nsteps:\n  - id: a\n    type: transform\n"
                         "    expression: \"[1, 2]\"\n    set: {v: " + valeur + "}\n")
        return m.ctx["state"]["v"], r

    def test_calcul(self):
        self.assertEqual(self.lancer("{type: integer, default: 3}", '{"+": [{"var": "state.v"}, 1]}')[0], 4)
        self.assertEqual(self.lancer("{type: list}", '{"var": "a.value"}')[0], [1, 2])

    def test_booleen_garde_le_vrai_ou_le_faux(self):
        self.assertIs(self.lancer("{type: boolean}", '{"and": [true, {"var": "a.value"}]}')[0], True)
        self.assertIs(self.lancer("{type: boolean, default: true}", '{"var": "a.inconnu"}')[0], False)

    def test_texte_false_donne_faux(self):
        y = ("name: f\nstate:\n  v: {type: boolean, default: true}\nsteps:\n  - id: a\n    type: transform\n"
             "    expression: \"1 == 2\"\n    set: {v: {var: a.output}}\n")
        self.assertIs(lancer(y)[0].ctx["state"]["v"], False)

    def test_dictionnaire_de_donnees(self):
        """Un dictionnaire dont la clé n'est pas un opérateur, ou à plusieurs clés, reste une donnée."""
        self.assertEqual(self.lancer("{type: dict}", '{"os": linux}')[0], {"os": "linux"})
        self.assertEqual(self.lancer("{type: dict}", '{"min": 1, "max": 2}')[0], {"min": 1, "max": 2})

    def test_regle_impossible_a_evaluer(self):
        valeur, r = self.lancer("{type: integer}", '{"+": [{"var": "a.output"}, 1]}')
        self.assertEqual((valeur, r["status"]), (0, "error"))
        self.assertIn("impossible à évaluer", r["message"])

    def test_operateurs_connus(self):
        import jsonlogic
        for operateur in jsonlogic.OPERATEURS:        # chacun est accepté par apply()
            with self.subTest(operateur=operateur):
                try:
                    jsonlogic.apply({operateur: [1, 1]}, {})
                except TypeError:
                    pass                              # nombre d'arguments


class LectureTests(unittest.TestCase):
    """05.05 : lecture de l'état dans les gabarits, les expressions et le routage."""

    def test_gabarits_expressions_et_routage(self):
        _, ev, r = lancer("""
name: l
state:
  notes: {type: list, reduce: append}
  n: {type: integer, reduce: add}
steps:
  - id: a
    type: transform
    expression: "'n' + str({{state.n}} + 1)"
    set: {notes: "{{a.output}}", n: 1}
    next_if:
      - when: {"<": [{"var": "state.n"}, 3]}
        goto: a
  - id: jamais
    type: log
    message: x
    skip_if: "{{state.n}} == 3"
  - id: jamais_non_plus
    type: log
    message: x
    skip_if_logic: {"==": [{"var": "state.n"}, 3]}
  - id: compte
    type: transform
    expression: "len({{state.notes}})"
  - id: fin
    type: end
    message: "{{state.notes}} {{state.notes.0}} {{compte.output}}"
""")
        self.assertEqual(r["message"], '["n1","n2","n3"] n1 3')
        self.assertEqual([e["step_id"] for e in ev if e["type"] == "step_start"], ["a", "a", "a", "compte", "fin"])


class ExempleHistoriqueTests(unittest.TestCase):
    """evolution-graphe/05-variables-etat/exemples/historique_erreurs.yaml, avec un faux agent."""

    def lancer(self, corrections):
        prompts = []

        def faux_agent(params):
            prompts.append(params["prompt"])
            Path("tmp/broken.py").write_text(corrections[len(prompts) - 1], encoding="utf-8")
            return {"output": "fait", "status": "ok"}

        exemple = ROOT / "evolution-graphe" / "05-variables-etat" / "exemples" / "historique_erreurs.yaml"
        avant = os.getcwd()
        with tempfile.TemporaryDirectory() as dossier:
            os.chdir(dossier)
            try:
                Path("tmp").mkdir()
                Path("tmp/broken.py").write_text("1 / 0", encoding="utf-8")
                with mock.patch.dict(engine.REGISTRY, {"agent": faux_agent}), \
                        contextlib.redirect_stdout(io.StringIO()):
                    moteur = engine.WorkflowEngine(str(exemple))
                    return prompts, moteur, moteur.run()
            finally:
                os.chdir(avant)

    def test_l_agent_voit_toutes_les_erreurs_precedentes(self):
        prompts, m, r = self.lancer(["int('x')", "print('réparé')"])
        self.assertEqual(r["status"], "done")
        self.assertNotIn("ValueError", prompts[0])
        self.assertIn("ZeroDivisionError", prompts[1])
        self.assertIn("ValueError", prompts[1])
        self.assertEqual((len(m.ctx["state"]["erreurs"]), m.ctx["state"]["corrige"]), (3, True))
        self.assertEqual(len(json.loads(r["message"])), 3)

    def test_l_historique_reste_lisible_apres_un_abandon(self):
        prompts, m, r = self.lancer(["1 / 0"] * 3)
        self.assertEqual((r["status"], len(prompts), len(m.ctx["state"]["erreurs"])), ("error", 3, 4))


class ControleTests(unittest.TestCase):
    """05.06 : contrôle par schema.check()."""

    def controler(self, declaration="{type: list}", affectation=None, message="x"):
        """Problèmes du workflow dont la seule variable est « v » : (erreurs, avertissements)."""
        y = f"name: c\nstate:\n  v: {declaration}\nsteps:\n  - id: a\n    type: log\n    message: \"{message}\"\n"
        if affectation:
            y += f"    set: {affectation}\n"
        return erreurs(y), avertissements(y)

    def test_declarations_correctes(self):
        for declaration in ["{type: list, reduce: append}", "{type: dict, reduce: merge, default: {a: 1}}",
                            "{type: number, reduce: add, default: 1.5}", "{type: string, description: un texte}",
                            "{type: boolean, default: }"]:
            with self.subTest(declaration):
                self.assertEqual(self.controler(declaration), ([], []))

    def test_declarations_refusees(self):
        for declaration, attendu in [("{type: int}", "type « int » inconnu"), ("{reduce: append}", "« type » manquant"),
                                     ("3", "attendu"), ("{type: [list]}", "inconnu"),
                                     ("{type: list, reduce: empiler}", "règle « reduce: empiler » inconnue"),
                                     ("{type: string, reduce: add}", "ne s'applique pas au type string"),
                                     ("{type: integer, default: abc}", "« abc » n'est pas un entier")]:
            with self.subTest(declaration):
                (erreur, *_), _ = self.controler(declaration)
                self.assertIn(attendu, erreur)
                self.assertIn("« v »", erreur)

    def test_bloc_ou_nom_invalide(self):
        for bloc in ["[v]", "3", "{1: {type: list}}", "{on: {type: list}}", "{'a.b': {type: list}}"]:
            with self.subTest(bloc):
                y = f"name: c\nstate: {bloc}\n" + ETAPE + "    set: {x: 1}\n"
                self.assertTrue(erreurs(y))
                self.assertEqual(lancer(y)[2]["status"], "error")

    def test_entree_nommee_state(self):
        self.assertTrue(erreurs("name: c\ninputs: {state: 1}\nstate: {v: {type: list}}\n" + ETAPE))

    def test_set_refuse(self):
        for declaration, affectation, attendu in [
            ("{type: list}", "{w: 1}", "« w » non déclarée"),
            ("{type: list}", "[v]", "doit être un dictionnaire"),
            ("{type: integer}", "{v: abc}", "« abc » n'est pas un entier"),
            ("{type: dict, reduce: merge}", "{v: {count: 3}}", "opérateur JsonLogic"),
        ]:
            with self.subTest(affectation):
                (erreur, *_), _ = self.controler(declaration, affectation)
                self.assertIn(attendu, erreur)

    def test_set_accepte(self):
        for declaration, affectation in [("{type: integer}", "{v: '{{a.output}}'}"), ("{type: integer}", "{v: '3'}"),
                                         ("{type: list, reduce: append}", "{v: {max: [1, 2]}}"),
                                         ("{type: dict}", "{v: {var: a.value}}"), ("{type: dict}", "{v: '{\"count\": 3}'}"),
                                         ("{type: boolean}", "{v: {'!': {var: state.v}}}")]:
            with self.subTest(affectation):
                self.assertEqual(self.controler(declaration, affectation), ([], []))

    def test_lecture_d_une_variable_non_declaree(self):
        self.assertIn("« vu » n'est pas déclarée", self.controler(message="{{state.vu}}")[1][0])
        self.assertIn("« vu » n'est pas déclarée",
                      self.controler("{type: boolean}", "{v: {'!': {var: state.vu}}}")[1][0])
        self.assertIn("précisez", self.controler(message="{{state}}")[1][0])
        self.assertEqual(self.controler(message="{{state.v}} {{state.v.0}}"), ([], []))

    def test_gabarit_dans_une_regle(self):
        self.assertIn("ne sont pas remplacées",
                      self.controler("{type: boolean}", "{v: {'==': ['{{a.output}}', x]}}")[1][0])

    def test_numero_de_ligne(self):
        y = "name: c\nstate:\n  ok: {type: list}\n  v: {type: int}\n" + ETAPE
        self.assertEqual([ligne for _, ligne, _ in schema.check(y)], [4])

    def test_schema_json(self):
        js = schema.json_schema()
        variable = js["properties"]["state"]["additionalProperties"]["properties"]
        self.assertEqual(variable["reduce"]["enum"], ["replace", "append", "add", "merge"])
        self.assertTrue(all("set" in v["properties"] for v in js["properties"]["steps"]["items"]["oneOf"]))
        self.assertEqual(json.loads((ROOT / "csflow.schema.json").read_text(encoding="utf-8")), js)

    def test_message_pour_un_non_technicien(self):
        import friendly
        for declaration, affectation in [("{type: int}", None), ("{type: list}", "{w: 1}"), ("{type: list}", "[v]")]:
            phrase = friendly.friendly_problem(self.controler(declaration, affectation)[0][0])
            self.assertIn("garde en mémoire", phrase)


if __name__ == "__main__":
    unittest.main()
