"""sortie_structuree.py et mot-clé output_schema de l'étape agent."""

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
import nodes.agent_node  # noqa: E402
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


class AgentTests(unittest.TestCase):
    """Étape agent avec output_schema, contre un faux CSAgent (SSE sur 127.0.0.1)."""

    SCHEMA = """
    output_schema:
      required: [categorie, urgence]
      properties:
        categorie: {enum: [bug, demande]}
        urgence: {type: integer, minimum: 1, maximum: 5}"""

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

    def _run(self, *reponses, schema=SCHEMA, options="", **kwargs):
        self.reponses[:] = [r if isinstance(r, tuple) else ("thought", r) for r in reponses]
        texte = f"""
name: t
steps:
  - id: analyse
    type: agent
    prompt: "Classe ce ticket"
    csagent_url: {self.url}{schema}{options}
    next_if:
      - when: {{">=": [{{"var": "analyse.data.urgence"}}, 4]}}
        goto: escalade
      - goto: normal
  - id: normal
    type: end
    message: normal
  - id: escalade
    type: end
    message: "escalade {{{{analyse.data.categorie}}}}"
"""
        with tempfile.TemporaryDirectory() as dossier, contextlib.redirect_stdout(io.StringIO()):
            chemin = Path(dossier) / "wf.yaml"
            chemin.write_text(texte, encoding="utf-8")
            return engine.WorkflowEngine(str(chemin), event_callback=self.evenements.append, **kwargs).run()

    def test_data_route_et_gabarit(self):
        r = self._run('Voici :\n```json\n{"categorie": "bug", "urgence": 4}\n```')
        self.assertEqual(r["ctx"]["analyse"]["data"], {"categorie": "bug", "urgence": 4})
        self.assertEqual((r["status"], r["message"]), ("done", "escalade bug"))
        self.assertTrue(self.prompts[0].startswith("Classe ce ticket\n\n"))
        self.assertIn('"type": "object"', self.prompts[0])          # type implicite de la racine

    def test_sans_schema_rien_ne_change(self):
        r = self._run('{"urgence": 5}', schema="")
        self.assertEqual(self.prompts, ["Classe ce ticket"])
        self.assertEqual(r["ctx"]["analyse"],
                         {"output": '{"urgence": 5}', "thoughts": '{"urgence": 5}', "status": "ok", "visits": 1})

    def test_relance_reussie(self):
        r = self._run('{"categorie": "bug", "urgence": 7}', '{"categorie": "bug", "urgence": 5}')
        self.assertEqual(r["message"], "escalade bug")
        self.assertEqual(len(self.prompts), 2)
        self.assertNotIn("précédente", self.prompts[0])
        self.assertIn("- urgence : 7 > maximum 5", self.prompts[1])
        self.assertEqual(r["ctx"]["analyse"]["thoughts"].count("categorie"), 2)
        alertes = [e["data"] for e in self.evenements if e["type"] == "agent_warning"]
        self.assertEqual(len(alertes), 1)
        self.assertIn("urgence : 7 > maximum 5", alertes[0])

    def test_deux_echecs_arretent_le_workflow(self):
        r = self._run("je ne sais pas", '{"categorie": "bug"}')
        self.assertEqual((r["status"], r["step_id"], len(self.prompts)), ("error", "analyse", 2))
        self.assertIn("aucun objet JSON lisible", self.prompts[1])
        self.assertIn("urgence : champ obligatoire manquant", r["message"])
        self.assertIn('Réponse reçue : {"categorie": "bug"}', r["message"])
        self.assertNotIn("data", r["ctx"]["analyse"])

    def test_deux_echecs_avec_continue_on_error(self):
        r = self._run("non", "non", options="\n    continue_on_error: true")
        self.assertEqual((r["status"], r["message"]), ("done", "normal"))
        self.assertEqual(r["ctx"]["analyse"]["status"], "error")

    def test_une_erreur_de_csagent_n_est_pas_relancee(self):
        r = self._run(("error", "quota dépassé"))
        self.assertEqual((r["status"], r["message"], len(self.prompts)), ("error", "quota dépassé", 1))

    def test_arret_demande_avant_la_relance(self):
        cancel = threading.Event()
        lire = nodes.agent_node._lire_reponse

        def lire_puis_arreter(*args):
            cancel.set()
            return lire(*args)

        with mock.patch.object(nodes.agent_node, "_lire_reponse", lire_puis_arreter):
            r = self._run("non", "non", cancel=cancel)
        self.assertEqual((r["status"], len(self.prompts)), ("cancelled", 1))

    def test_demo_classement(self):
        for urgence, message in ((5, "Urgence 5 (bug) : escalade"), (1, "Ticket bug mis en file")):
            with self.subTest(urgence=urgence), contextlib.redirect_stdout(io.StringIO()), \
                    mock.patch.dict(nodes.agent_node._settings, {"url": self.url}), \
                    mock.patch.object(nodes.agent_node, "READY_WAIT", None):
                self.reponses[:] = [("thought", json.dumps({"categorie": "bug", "urgence": urgence}))]
                r = engine.WorkflowEngine(str(ROOT / "workflows" / "demo_classement.yaml")).run()
                self.assertEqual(r["status"], "done")
                self.assertIn(message, [v["output"] for v in r["ctx"].values()])


if __name__ == "__main__":
    unittest.main()
