"""Étape `route` : CSAgent choisit la suite parmi des branches déclarées (evolution-graphe, étape 06)."""

import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import engine  # noqa: E402
import friendly  # noqa: E402
import portal  # noqa: E402
import schema  # noqa: E402
import sortie_structuree  # noqa: E402


def reponse(choix, raison="parce que"):
    return json.dumps({"choix": choix, "raison": raison}, ensure_ascii=False)


class AvecFauxCSAgent(unittest.TestCase):
    """Un faux CSAgent (SSE sur 127.0.0.1) qui donne les réponses prévues, une par appel."""

    def setUp(self):
        self.prompts, self.reponses, self.evenements = [], [], []
        test = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                test.prompts.append(parse_qs(urlparse(self.path).query)["prompt"][0])
                self.send_response(200)
                self.end_headers()
                kind, data = test.reponses.pop(0)
                for ev in ({"type": kind, "data": data}, {"type": "done", "data": ""}):
                    self.wfile.write(b"data: " + json.dumps(ev).encode() + b"\n\n")

        serveur = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=serveur.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(serveur.server_close)
        self.addCleanup(serveur.shutdown)
        self.url = f"http://127.0.0.1:{serveur.server_port}"
        sans_proxy = mock.patch.dict(os.environ, {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"})
        sans_proxy.start()
        self.addCleanup(sans_proxy.stop)

    ROUTE = """
    question: "Que faire de {{demande}} ?"
    choices:
      doc: "une procédure"
      code: "une erreur dans du code"
      humain: "demande ambiguë"
    default: humain"""

    def lancer(self, *reponses, route=ROUTE, options="", **kwargs):
        """Lance un workflow dont l'étape « r » est la route ; renvoie le résultat de run()."""
        self.reponses[:] = [r if isinstance(r, tuple) else ("thought", r) for r in reponses]
        texte = f"""
name: t
inputs: {{demande: "l'imprimante"}}
steps:
  - id: r
    type: route
    csagent_url: {self.url}{route}{options}
  - id: code
    type: end
    message: "code"
  - id: doc
    type: end
    message: "doc : {{{{r.output}}}}, {{{{r.raison}}}}"
  - id: humain
    type: end
    message: "humain : {{{{r.raison}}}}"
"""
        with tempfile.TemporaryDirectory() as dossier, contextlib.redirect_stdout(io.StringIO()):
            chemin = Path(dossier) / "wf.yaml"
            chemin.write_text(texte, encoding="utf-8")
            return engine.WorkflowEngine(str(chemin), event_callback=self.evenements.append, **kwargs).run()

    def alertes(self, kind="workflow_warning"):
        return [e.get("message") or e.get("data") for e in self.evenements if e["type"] == kind]


class ChoixTests(AvecFauxCSAgent):
    """06.01 : le choix de CSAgent désigne l'étape suivante."""

    def test_suit_le_choix_et_garde_la_raison(self):
        r = self.lancer(reponse("doc", "question de procédure"))
        self.assertEqual((r["status"], r["message"]), ("done", "doc : doc, question de procédure"))
        self.assertEqual({k: r["ctx"]["r"][k] for k in ("output", "choix", "raison", "status")},
                         {"output": "doc", "choix": "doc", "raison": "question de procédure", "status": "ok"})

    def test_raison_dans_l_evenement(self):
        self.lancer(reponse("code", "trace Python"))
        fins = {e["step_id"]: e for e in self.evenements if e["type"] == "step_done"}
        self.assertEqual((fins["r"]["output"], fins["r"]["raison"]), ("code", "trace Python"))
        self.assertNotIn("raison", fins["code"])

    def test_un_bon_choix_sans_raison_suffit(self):
        for texte in ('{"choix": "doc"}', '{"choix": "doc", "raison": null}'):
            with self.subTest(texte):
                r = self.lancer(texte)
                self.assertEqual((r["ctx"]["r"]["choix"], r["ctx"]["r"]["raison"]), ("doc", ""))
        self.assertEqual(len(self.prompts), 2)                        # aucune relance

    def test_etape_sautee_suit_la_branche_par_defaut(self):
        r = self.lancer(options='\n    skip_if: "True"')
        self.assertEqual((r["message"], self.prompts), ("humain : ", []))

    def test_etape_sautee_sans_default_suit_le_premier_choix(self):
        r = self.lancer(route=self.ROUTE.replace("    default: humain", ""), options='\n    skip_if: "True"')
        self.assertTrue(r["message"].startswith("doc"))

    def test_erreur_de_csagent_arrete_le_workflow(self):
        r = self.lancer(("error", "quota dépassé"))
        self.assertEqual((r["status"], r["message"], len(self.prompts)), ("error", "quota dépassé", 1))

    def test_erreur_toleree_suit_la_branche_par_defaut(self):
        r = self.lancer(("error", "quota dépassé"), options="\n    continue_on_error: true")
        self.assertEqual((r["status"], r["step_id"]), ("done", "humain"))

    def test_deux_passages_dans_une_boucle(self):
        route = self.ROUTE.replace('doc: "une procédure"', 'r: "à revoir"')
        r = self.lancer(reponse("r"), reponse("code"), route=route, options="\n    max_visits: 3")
        self.assertEqual((r["message"], r["ctx"]["r"]["visits"]), ("code", 2))


class HorsListeTests(AvecFauxCSAgent):
    """06.02 : une réponse qui n'est aucun des choix mène à la branche par défaut."""

    def test_choix_inconnu(self):
        r = self.lancer(reponse("autre"), reponse("ailleurs"))
        self.assertEqual((r["status"], r["message"]), ("done", "humain : réponse hors liste, branche par défaut"))
        self.assertEqual((r["ctx"]["r"]["choix"], r["ctx"]["r"]["status"], len(self.prompts)), ("humain", "ok", 2))
        self.assertEqual(len(self.alertes()), 1)
        for attendu in ("« r »", "branche par défaut « humain »", '"ailleurs"'):
            self.assertIn(attendu, self.alertes()[0])

    def test_reponse_sans_json(self):
        r = self.lancer("je ne sais pas", "vraiment pas")
        self.assertEqual(r["step_id"], "humain")
        self.assertIn("aucun objet JSON lisible", self.alertes()[0])

    def test_la_relance_peut_suffire(self):
        r = self.lancer("plutôt la doc", reponse("doc"))
        self.assertEqual((r["ctx"]["r"]["choix"], self.alertes()), ("doc", []))
        self.assertIn("aux choix proposés", self.alertes("agent_warning")[0])
        self.assertNotIn("output_schema", self.alertes("agent_warning")[0])

    def test_sans_default_le_premier_choix(self):
        r = self.lancer("non", "non", route=self.ROUTE.replace("    default: humain", ""))
        self.assertEqual(r["step_id"], "doc")

    def test_default_hors_des_choix(self):
        route = self.ROUTE.replace('      humain: "demande ambiguë"\n', "")
        r = self.lancer(reponse("humain"), reponse("humain"), route=route)      # jamais proposé à CSAgent
        self.assertEqual((r["step_id"], len(self.alertes())), ("humain", 1))

    def test_arret_demande_pendant_la_question(self):
        cancel = threading.Event()
        with mock.patch("nodes.agent_node._lire_reponse", lambda *a: (cancel.set(), (None, ["x"]))[1]):
            r = self.lancer("non", cancel=cancel)
        self.assertEqual((r["status"], self.alertes()), ("cancelled", []))

    def test_dans_un_sous_workflow_l_avertissement_situe_l_etape(self):
        self.reponses[:] = [("thought", "non"), ("thought", "non")]
        with tempfile.TemporaryDirectory() as dossier, contextlib.redirect_stdout(io.StringIO()):
            Path(dossier, "enfant.yaml").write_text(f"""
steps:
  - {{id: r, type: route, csagent_url: "{self.url}", question: q, choices: {{fin: x}}, default: fin}}
  - {{id: fin, type: end, message: ok}}
""", encoding="utf-8")
            parent = Path(dossier, "parent.yaml")
            parent.write_text("steps:\n  - {id: appel, type: workflow, path: enfant.yaml}\n", encoding="utf-8")
            engine.WorkflowEngine(str(parent), event_callback=self.evenements.append).run()
        self.assertTrue(self.alertes()[0].startswith("étape « appel » (enfant.yaml) : étape « r » : route"), self.alertes())


class ConsigneTests(AvecFauxCSAgent):
    """06.03 : question envoyée à CSAgent."""

    def test_question_choix_puis_schema(self):
        self.lancer(reponse("doc"))
        prompt = self.prompts[0]
        self.assertTrue(prompt.startswith(
            "Que faire de l'imprimante ?\n\nRéponds par l'un de ces choix :\n"
            "- doc : une procédure\n- code : une erreur dans du code\n- humain : demande ambiguë\n"), prompt)
        self.assertEqual(sortie_structuree.extraire_json(prompt)["properties"]["choix"], {"enum": ["doc", "code", "humain"]})

    def test_gabarit_dans_une_description_et_description_vide(self):
        route = """
    question: q
    choices: {doc: "tout sur {{demande}}", code: }"""
        self.lancer(reponse("doc"), route=route)
        self.assertIn("- doc : tout sur l'imprimante\n- code\n", self.prompts[0])

    def test_la_relance_rappelle_la_question(self):
        self.lancer("non", reponse("doc"))
        self.assertTrue(self.prompts[1].startswith("Que faire de l'imprimante ?"))
        self.assertIn("aucun objet JSON lisible", self.prompts[1])


class ControleTests(unittest.TestCase):
    """06.04 : contrôle par `engine.py --check`."""

    @staticmethod
    def _check(*lignes):
        return schema.check("name: t\nsteps:\n  - id: r\n    type: route\n"
                            + "".join(f"    {ligne}\n" for ligne in lignes)
                            + "  - id: code\n    type: end\n  - id: doc\n    type: end\n")

    def test_route_correcte(self):
        self.assertEqual(self._check("question: q", 'choices: {code: "a", doc: "b"}', "default: doc"), [])

    def test_erreurs_sur_leur_ligne(self):
        for attendu, ligne, lignes in (
                ("« question » manquant", 3, ['choices: {code: "a"}', "default: doc"]),
                ("« choices » manquant", 3, ["question: q", "default: doc"]),
                ("« question » doit être un texte", 5, ["question:", 'choices: {code: "a"}', "default: doc"]),
                ("dictionnaire non vide", 6, ["question: q", "choices: {}", "default: doc"]),
                ("dictionnaire non vide", 6, ["question: q", "choices: [code, doc]", "default: doc"]),
                ("dictionnaire non vide", 6, ["question: q", "choices:", "default: doc"]),
                ("vouliez-vous dire « code »", 6, ["question: q", 'choices: {cod: "a"}', "default: doc"]),
                ("le choix « True » doit être un texte", 6, ["question: q", 'choices: {yes: "a"}', "default: doc"]),
                ("la description de « code »", 6, ["question: q", "choices: {code: {a: b}}", "default: doc"]),
                ("vouliez-vous dire « doc »", 7, ["question: q", 'choices: {code: "a"}', "default: docs"]),
                ("« default: None » ne désigne", 7, ["question: q", 'choices: {code: "a"}', "default:"]),
                ("« default: {{x}} » ne désigne", 7, ["question: q", 'choices: {code: "a"}', 'default: "{{x}}"'])):
            with self.subTest(attendu=attendu, lignes=lignes):
                trouves = [(lvl, line) for lvl, line, m in self._check(*lignes) if attendu in m]
                self.assertEqual(trouves, [("error", ligne)])

    def test_avertissements(self):
        for attendu, lignes in (
                ("le premier (« code ») sera suivi", ["question: q", 'choices: {code: "a", doc: "b"}']),
                ("n'a pas de description", ["question: q", "choices: {code: }", "default: doc"]),
                ("« next » est sans effet", ["question: q", 'choices: {code: "a"}', "default: doc", "next: doc"])):
            with self.subTest(attendu=attendu):
                (niveau, _, message), = self._check(*lignes)
                self.assertEqual(niveau, "warn")
                self.assertIn(attendu, message)
                self.assertNotIn("à revoir", friendly.friendly_problem(message))

    def test_schema_json(self):
        variantes = {v["properties"]["type"]["const"]: v
                     for v in schema.json_schema()["properties"]["steps"]["items"]["oneOf"]}
        self.assertEqual(variantes["route"]["properties"]["choices"]["type"], "object")
        self.assertLessEqual({"question", "choices"}, set(variantes["route"]["required"]))


class GrapheTests(AvecFauxCSAgent):
    """06.05 : arêtes, boucles, étiquettes et historique."""

    ETAPES = [{"id": "r", "type": "route", "choices": {"a": "premier", "b": None, "zz": "absent"}, "default": "c"},
              {"id": "a", "type": "log", "next": "r"}, {"id": "b", "type": "end"}, {"id": "c", "type": "end"}]

    def test_aretes(self):
        self.assertEqual([(e["to"], e["kind"], e["label"]) for e in schema.aretes(self.ETAPES) if e["from"] == "r"],
                         [("a", "route", "premier"), ("b", "route", ""), ("c", "route", "par défaut")])
        for choices in (None, ["a"], "a"):                                    # fichier en erreur : pas de plantage
            self.assertEqual(schema.aretes([{**self.ETAPES[0], "choices": choices, "default": ["a"]}]), [])

    def test_route_dans_une_boucle_sans_limite(self):
        texte = ("name: t\nsteps:\n  - id: r\n    type: route\n    question: q\n    default: fin\n{}"
                 "    choices: {{suite: x, fin: y}}\n  - id: suite\n    type: log\n    message: m\n    next: r\n"
                 "  - id: fin\n    type: end\n")
        self.assertIn("« r » (route) : dans un cycle sans limite (r, suite)", schema.check(texte.format(""))[0][2])
        self.assertEqual(schema.check(texte.format("    max_visits: 3\n")), [])

    def test_portail(self):
        with tempfile.TemporaryDirectory() as dossier:
            p = portal.Portal(ROOT / "workflows", Path(dossier) / "runs.jsonl", base_dir=ROOT)
            g = p.graph("tri_demandes.yaml")
            self.assertEqual([n["shape"] for n in g["nodes"]], ["decision", "step", "step", "step", "end"])
            self.assertEqual(sum(e["kind"] == "route" for e in g["edges"]), 3)
            self.assertTrue(p.card("tri_demandes.yaml")["tags"]["agent"])

            rec = p.recorder("tri_demandes.yaml")
            rec.on_event({"type": "workflow_start", "steps": [{"id": "r", "type": "route"}, {"id": "a", "type": "log"}]})
            for choix, raison in (("a", "une procédure"), ("r", "à revoir")):
                rec.on_event({"type": "step_start", "step_id": "r"})
                rec.on_event({"type": "step_done", "step_id": "r", "output": choix, "raison": raison})
            etapes = rec.finish()["steps"]
        self.assertEqual(etapes[0]["routes"], [{"choix": "a", "raison": "une procédure"}, {"choix": "r", "raison": "à revoir"}])
        self.assertNotIn("routes", etapes[1])

    def test_l_interface_recoit_les_choix(self):
        self.lancer(reponse("doc"))
        route = self.evenements[0]["steps"][0]
        self.assertEqual((list(route["choices"]), route["default"]), (["doc", "code", "humain"], "humain"))


class ExempleTests(AvecFauxCSAgent):
    """workflows/tri_demandes.yaml, avec un faux CSAgent."""

    def _lancer_exemple(self, *reponses):
        self.reponses[:] = [("thought", r) for r in reponses]
        with contextlib.redirect_stdout(io.StringIO()), mock.patch("nodes.agent_node.READY_WAIT", None), \
                mock.patch.dict("nodes.agent_node._settings", {"url": self.url}):
            return engine.WorkflowEngine(str(ROOT / "workflows" / "tri_demandes.yaml"),
                                         input_wait=lambda demande: {"cancelled": True}).run()

    def test_vers_la_procedure(self):
        r = self._lancer_exemple(reponse("recherche_doc", "procédure"), "1. Ouvrir une session…")
        self.assertEqual((r["status"], r["message"]), ("done", "Demande traitée par « recherche_doc » (procédure)"))
        self.assertIn("Donne la procédure", self.prompts[1])
        self.assertNotIn("analyse_code", r["ctx"])

    def test_vers_un_humain(self):
        r = self._lancer_exemple("?", "?")
        self.assertEqual(r["step_id"], "humain")                      # saisie annulée par le test
        self.assertEqual(r["ctx"]["aiguillage"]["choix"], "humain")


if __name__ == "__main__":
    unittest.main()
