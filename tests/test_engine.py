"""Tests unitaires du moteur : résolution de templates et évaluation de skip_if.

Lancement (depuis la racine) :
    py -m unittest discover -s tests -p "test_*.py" -v
"""

import os
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import resolve, resolve_all, eval_expr  # noqa: E402


class ResolveTests(unittest.TestCase):
    """engine.resolve : substitution de {{...}}, champs, inputs, builtins."""

    def test_default_field_is_output(self):
        ctx = {"a": {"output": "x"}}
        self.assertEqual(resolve("{{a}}", ctx), "x")

    def test_explicit_field(self):
        ctx = {"a": {"output": "x", "returncode": 3}}
        self.assertEqual(resolve("{{a.returncode}}", ctx), "3")

    def test_missing_step_ref_is_empty_string(self):
        self.assertEqual(resolve("{{inexistant.output}}", {}), "")

    def test_missing_field_is_empty_string(self):
        ctx = {"a": {"output": "x"}}
        self.assertEqual(resolve("{{a.stderr}}", ctx), "")

    def test_mixed_text(self):
        ctx = {"a": {"output": "12"}}
        self.assertEqual(resolve("rc={{a.output}} ok", ctx), "rc=12 ok")

    def test_inputs_seeded_like_engine(self):
        # engine.WorkflowEngine pré-remplit ctx[k] = {"output": str(v), "value": v}
        ctx = {"date_reference": {"output": "2026-10-16", "value": "2026-10-16"}}
        self.assertEqual(resolve("{{date_reference}}", ctx), "2026-10-16")

    def test_builtin_env(self):
        os.environ["CSFLOW_TEST_VAR"] = "valeur-de-test"
        self.assertEqual(resolve("{{env.CSFLOW_TEST_VAR}}", {}), "valeur-de-test")

    def test_builtin_now(self):
        self.assertRegex(resolve("{{now}}", {}), r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")

    def test_no_template_is_unchanged(self):
        self.assertEqual(resolve("pas de variable", {}), "pas de variable")

    def test_resolve_all_recursive(self):
        ctx = {"n": {"output": "5"}, "s": {"output": "ok"}}
        self.assertEqual(
            resolve_all({"a": "{{n.output}}", "b": ["{{s.output}}", 3]}, ctx),
            {"a": "5", "b": ["ok", 3]},
        )


class EvalExprTests(unittest.TestCase):
    """engine.eval_expr : la sémantique exacte de skip_if."""

    def test_rouge_does_not_skip_escalade(self):
        # copil_projet.yaml : statut ROUGE → escalade ne doit PAS être sautée
        ctx = {"statut": {"output": "ROUGE"}}
        self.assertFalse(eval_expr("'{{statut.output}}' != 'ROUGE'", ctx))

    def test_vert_skips_escalade(self):
        ctx = {"statut": {"output": "VERT"}}
        self.assertTrue(eval_expr("'{{statut.output}}' != 'ROUGE'", ctx))

    def test_returncode_failure_does_not_skip_fix(self):
        # demo_autofix / dev_fix_tests : tests qui échouent → correction
        ctx = {"first_run": {"returncode": 1}}
        self.assertFalse(eval_expr("{{first_run.returncode}} == 0", ctx))

    def test_returncode_success_skips_fix(self):
        ctx = {"first_run": {"returncode": 0}}
        self.assertTrue(eval_expr("{{first_run.returncode}} == 0", ctx))

    def test_missing_ref_evaluates_safely(self):
        # ref manquante → "" → l'expression reste évaluable, sans crash
        self.assertTrue(eval_expr("'{{x.output}}' != 'ROUGE'", {}))
        self.assertFalse(eval_expr("{{x.output}} == 0", {}))

    def test_bad_syntax_returns_false(self):
        self.assertFalse(eval_expr("pas du python {{", {}))

    def test_builtins_are_stripped(self):
        # '__builtins__': {} → aucun import/système ne doit s'exécuter
        self.assertFalse(eval_expr("__import__('os').system('exit 0')", {}))



class SkipIfBranchTests(unittest.TestCase):
    """Une étape sautée par skip_if poursuit le flux normal (on_approve), jamais on_reject (issue #5)."""

    def _run(self, yaml_text):
        import tempfile
        from pathlib import Path
        from engine import WorkflowEngine
        events = []
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "wf.yaml"
            path.write_text(yaml_text, encoding="utf-8")
            WorkflowEngine(str(path), event_callback=events.append).run()
        return events

    GATE_LOOP = """
name: demo-skip-loop
steps:
- id: go
  type: shell
  cmd: echo ok
- id: gate
  type: human_approval
  skip_if: "1 == 1"
  message: jamais vue
  on_approve: fin_ok
  on_reject: go
- id: fin_ok
  type: end
  message: flux normal
"""

    def test_porte_sautee_suit_on_approve_et_termine(self):
        events = self._run(self.GATE_LOOP)
        self.assertEqual([e["type"] for e in events if e["type"] in ("workflow_done", "workflow_error")], ["workflow_done"])
        self.assertEqual([e["step_id"] for e in events if e["type"] == "step_skip"], ["gate"])
        self.assertEqual(sum(1 for e in events if e["type"] == "step_start" and e["step_id"] == "go"), 1)

    def test_porte_sautee_ne_visite_jamais_on_reject(self):
        events = self._run(self.GATE_LOOP)
        starts = [e["step_id"] for e in events if e["type"] == "step_start"]
        self.assertEqual(starts, ["go", "fin_ok"])


class NonRegressionRoutageTests(unittest.TestCase):
    """Comportement actuel du routage et des garde-fous, figé avant les évolutions du moteur
    (evolution-graphe, étape 00.01). Ces tests doivent rester verts à chaque étape."""

    def _run(self, yaml_text):
        import tempfile
        from engine import WorkflowEngine
        events = []
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "wf.yaml"
            path.write_text(yaml_text, encoding="utf-8")
            engine = WorkflowEngine(str(path), event_callback=events.append)
            engine.run()
        return engine, events

    @staticmethod
    def _starts(events):
        return [e["step_id"] for e in events if e["type"] == "step_start"]

    def test_workflow_start_transmet_next_if(self):
        """Étape 03.03 : l'interface reçoit les branches de next_if au démarrage."""
        _, events = self._run("""
name: d
steps:
  - id: statut
    type: transform
    expression: "'VERT'"
    next_if:
      - when: {"==": [{"var": "statut.output"}, "ROUGE"]}
        goto: alerte
      - goto: fin
  - id: alerte
    type: log
    message: "x"
  - id: fin
    type: end
""")
        steps = {s["id"]: s for s in next(e for e in events if e["type"] == "workflow_start")["steps"]}
        self.assertEqual([b.get("goto") for b in steps["statut"]["next_if"]], ["alerte", "fin"])
        self.assertIsNone(steps["fin"]["next_if"])

    def test_next_if_choisit_la_premiere_branche_vraie(self):
        _, events = self._run("""
name: routage
steps:
  - id: statut
    type: transform
    expression: "'ROUGE'"
    next_if:
      - when: {"==": [{"var": "statut.output"}, "ROUGE"]}
        goto: escalade
      - goto: fin
  - id: autre
    type: log
    message: "ne doit pas s'exécuter"
  - id: escalade
    type: log
    message: "escalade"
    next: fin
  - id: fin
    type: end
""")
        self.assertEqual(self._starts(events), ["statut", "escalade", "fin"])

    def test_branche_sans_when_sert_de_defaut(self):
        _, events = self._run("""
name: defaut
steps:
  - id: statut
    type: transform
    expression: "'VERT'"
    next_if:
      - when: {"==": [{"var": "statut.output"}, "ROUGE"]}
        goto: escalade
      - goto: fin
  - id: escalade
    type: log
    message: "x"
  - id: fin
    type: end
""")
        self.assertEqual(self._starts(events), ["statut", "fin"])

    def test_boucle_infinie_arretee_par_max_step_runs(self):
        import engine
        _, events = self._run("""
name: boucle
steps:
  - id: a
    type: transform
    expression: "'x'"
    next: a
""")
        self.assertIn("workflow_error", [e["type"] for e in events])
        self.assertNotIn("workflow_done", [e["type"] for e in events])
        self.assertEqual(self._starts(events).count("a"), engine.MAX_STEP_RUNS)

    def test_ctx_contient_le_resultat_de_chaque_etape(self):
        engine, _ = self._run("""
name: ctx
steps:
  - id: a
    type: transform
    expression: "'bonjour'"
  - id: fin
    type: end
    message: "{{a.output}}"
""")
        self.assertEqual(engine.ctx["a"]["output"], "bonjour")
        self.assertEqual(engine.ctx["fin"]["output"], "bonjour")



class CheminsImbriquesTests(unittest.TestCase):
    """Gabarits {{etape.chemin.imbriqué}} (evolution-graphe, étape 00.02)."""

    CTX = {"a": {"output": "x", "returncode": 0, "value": None,
                 "data": {"urgence": 4, "tags": ["p1", "p2"], "titre": "Café",
                          "liste": [{"nom": "n0"}, {"nom": "n1"}]}}}

    def test_champ_puis_index_puis_champ(self):
        self.assertEqual(resolve("{{a.data.liste.1.nom}}", self.CTX), "n1")

    def test_json_compact_et_unicode(self):
        self.assertEqual(resolve("{{a.data.liste.0}}", self.CTX), '{"nom":"n0"}')
        self.assertIn('"titre":"Café"', resolve("{{a.data}}", self.CTX))

    def test_scalaires_rendus_comme_avant(self):
        self.assertEqual(resolve("{{a.value}}", self.CTX), "None")
        self.assertEqual(resolve("{{a.returncode}}", self.CTX), "0")

    def test_chemin_dans_une_chaine_donne_vide(self):
        self.assertEqual(resolve("{{a.output.0}}", self.CTX), "")

    def test_champ_dont_le_nom_contient_un_point_reste_lisible(self):
        ctx = {"a": {"output": "x", "v1.2": "ancien"}}
        self.assertEqual(resolve("{{a.v1.2}}", ctx), "ancien")

    def test_dans_un_workflow_transform_puis_log(self):
        import tempfile
        from engine import WorkflowEngine
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "wf.yaml"
            path.write_text("""
name: imbrique
steps:
  - id: a
    type: transform
    expression: "{'categorie': 'bug', 'tags': ['ui', 'urgent']}"
  - id: b
    type: transform
    expression: "len({{a.value.tags}})"
  - id: fin
    type: end
    message: "{{a.value.categorie}} / {{a.value.tags.1}} / {{b}}"
""", encoding="utf-8")
            engine = WorkflowEngine(str(path), event_callback=lambda ev: None)
            engine.run()
        # dans une expression transform, la liste reste une valeur Python (pas du texte JSON)
        self.assertEqual(engine.ctx["b"]["value"], 2)
        self.assertEqual(engine.ctx["fin"]["output"], "bug / urgent / 2")



class ResultatRunTests(unittest.TestCase):
    """WorkflowEngine.run() renvoie {status, message, step_id, ctx} (evolution-graphe, étape 00.03)."""

    def _run(self, yaml_text, **kwargs):
        import tempfile
        from engine import WorkflowEngine
        events = []
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "wf.yaml"
            path.write_text(yaml_text, encoding="utf-8")
            engine = WorkflowEngine(str(path), event_callback=events.append, **kwargs)
            result = engine.run()
        return engine, events, result

    def test_done_avec_end(self):
        engine, _, r = self._run("""
name: ok
steps:
  - id: a
    type: transform
    expression: "'Alice'"
  - id: fin
    type: end
    message: "bonjour {{a}}"
""")
        self.assertEqual(set(r), {"status", "message", "step_id", "ctx"})
        self.assertEqual((r["status"], r["message"], r["step_id"]), ("done", "bonjour Alice", "fin"))
        self.assertIs(r["ctx"], engine.ctx)

    def test_done_sans_end(self):
        _, events, r = self._run("""
name: sans-fin
steps:
  - id: a
    type: transform
    expression: "'x'"
  - id: b
    type: log
    message: "dernier"
""")
        self.assertEqual((r["status"], r["message"], r["step_id"]), ("done", "", "b"))
        self.assertEqual(events[-1]["type"], "workflow_done")

    def test_error_d_une_etape(self):
        _, events, r = self._run("""
name: ko
steps:
  - id: casse
    type: python
    code: "print('boum'); raise SystemExit(3)"
  - id: fin
    type: end
""")
        self.assertEqual((r["status"], r["step_id"]), ("error", "casse"))
        self.assertIn("boum", r["message"])
        # les événements sont inchangés : step_error puis workflow_error « Workflow aborted »
        self.assertEqual([e["type"] for e in events][-2:], ["step_error", "workflow_error"])

    def test_continue_on_error_poursuit_et_termine(self):
        _, _, r = self._run("""
name: tolere
steps:
  - id: casse
    type: python
    code: "raise SystemExit(3)"
    continue_on_error: true
  - id: fin
    type: end
    message: "rc={{casse.returncode}}"
""")
        self.assertEqual((r["status"], r["message"]), ("done", "rc=3"))

    def test_error_de_controle_du_fichier(self):
        engine, _, r = self._run("""
name: invalide
steps:
  - id: a
    type: type_qui_n_existe_pas
""")
        self.assertEqual((r["status"], r["step_id"]), ("error", None))
        self.assertTrue(r["message"].startswith("Workflow non exécuté"), r["message"])
        self.assertNotIn("a", engine.ctx)

    def test_error_max_step_runs(self):
        _, _, r = self._run("""
name: boucle
steps:
  - id: a
    type: transform
    expression: "'x'"
    next: a
""")
        self.assertEqual((r["status"], r["step_id"]), ("error", "a"))
        self.assertIn("boucle probable", r["message"])

    def test_cancelled_avant_la_premiere_etape(self):
        import threading
        stop = threading.Event()
        stop.set()
        _, events, r = self._run("""
name: stop
steps:
  - id: a
    type: transform
    expression: "'x'"
""", cancel=stop)
        self.assertEqual((r["status"], r["step_id"]), ("cancelled", "a"))
        self.assertNotIn("step_start", [e["type"] for e in events])
        self.assertEqual(events[-1]["type"], "workflow_cancelled")


class MaxVisitsTests(unittest.TestCase):
    """Nombre de passages par étape : {{id.visits}} (evolution-graphe, étape 01)."""

    _run = ResultatRunTests._run

    def _demarrees(self, events):
        return [e["step_id"] for e in events if e["type"] == "step_start"]

    # ── 01.01 : compteur ──────────────────────────────────────────────────────
    def test_visits_borne_une_boucle_et_se_lit_dans_un_gabarit(self):
        engine, events, r = self._run("""
name: visites
steps:
  - id: a
    type: transform
    expression: "'x'"
    next_if:
      - when: {">=": [{"var": "a.visits"}, 3]}
        goto: fin
      - goto: a
  - id: fin
    type: end
    message: "{{a.visits}}"
""")
        self.assertEqual(self._demarrees(events), ["a", "a", "a", "fin"])
        self.assertEqual((r["status"], r["message"]), ("done", "3"))
        self.assertEqual(engine.ctx["fin"]["visits"], 1)

    def test_visits_compte_une_etape_sautee_et_une_etape_en_erreur(self):
        engine, _, _ = self._run("""
name: visites
steps:
  - id: sautee
    type: transform
    expression: "'x'"
    skip_if: "1 == 1"
  - id: casse
    type: python
    code: "raise SystemExit(3)"
    continue_on_error: true
""")
        self.assertEqual(engine.ctx["sautee"], {"output": "", "status": "skipped", "visits": 1})
        self.assertEqual((engine.ctx["casse"]["status"], engine.ctx["casse"]["visits"]), ("error", 1))

    # ── 01.02 : limite ────────────────────────────────────────────────────────
    def test_le_passage_de_trop_arrete_en_erreur_sans_executer_l_etape(self):
        engine, events, r = self._run("""
name: limite
steps:
  - id: a
    type: transform
    expression: "'x'"
    max_visits: 3
    next: a
""")
        self.assertEqual(self._demarrees(events), ["a", "a", "a"])
        self.assertEqual((r["status"], r["step_id"]), ("error", "a"))
        self.assertEqual(r["message"], "étape « a » : max_visits (3) atteint")
        self.assertEqual([e["message"] for e in events if e["type"] == "workflow_error"], [r["message"]])
        self.assertEqual(engine.ctx["a"]["visits"], 3)          # le passage refusé n'est pas compté

    def test_limite_jamais_atteinte_ne_change_rien(self):
        _, events, r = self._run("""
name: limite
steps:
  - id: a
    type: transform
    expression: "'x'"
    max_visits: 1
  - id: fin
    type: end
    message: "ok"
""")
        self.assertEqual((r["status"], r["message"]), ("done", "ok"))
        self.assertNotIn("workflow_error", [e["type"] for e in events])

    # ── 01.03 : sortie de secours ─────────────────────────────────────────────
    def test_on_max_visits_saute_l_etape_et_va_a_la_cible(self):
        _, events, r = self._run("""
name: secours
steps:
  - id: a
    type: transform
    expression: "'x'"
    max_visits: 2
    on_max_visits: secours
    next: a
  - id: secours
    type: log
    message: "abandon"
  - id: fin
    type: end
    message: "{{a.output}} après {{a.visits}} passages"
""")
        self.assertEqual(self._demarrees(events), ["a", "a", "secours", "fin"])
        self.assertEqual((r["status"], r["message"]), ("done", "x après 2 passages"))
        skip, = [e for e in events if e["type"] == "step_skip"]
        self.assertEqual((skip["step_id"], skip["cause"], skip["reason"]), ("a", "max_visits", "max_visits (2) atteint"))

    def test_sorties_de_secours_circulaires_arretees_par_max_step_runs(self):
        _, _, r = self._run("""
name: circulaire
steps:
  - id: a
    type: transform
    expression: "'x'"
    max_visits: 1
    on_max_visits: b
    next: b
  - id: b
    type: transform
    expression: "'x'"
    max_visits: 1
    on_max_visits: a
    next: a
""")
        self.assertEqual(r["status"], "error")
        self.assertIn("boucle probable", r["message"])


class DemoAutofixTests(unittest.TestCase):
    """workflows/demo_autofix.yaml : la boucle « corriger puis relancer » est bornée (faux agent)."""

    def _run(self, repare_au_passage):
        import tempfile
        from unittest import mock
        import engine
        appels = []

        def faux_agent(params):
            appels.append(params["prompt"])
            if len(appels) == repare_au_passage:
                Path("tmp/broken.py").write_text("print('réparé')", encoding="utf-8")
            return {"output": "fait", "status": "ok"}

        avant = os.getcwd()
        with tempfile.TemporaryDirectory() as folder:
            os.chdir(folder)                     # le workflow écrit dans tmp/ (chemin relatif)
            try:
                with mock.patch.dict(engine.REGISTRY, {"agent": faux_agent}):
                    r = engine.WorkflowEngine(str(ROOT / "workflows" / "demo_autofix.yaml")).run()
            finally:
                os.chdir(avant)
        return appels, r

    def test_repare_au_deuxieme_passage(self):
        appels, r = self._run(repare_au_passage=2)
        self.assertEqual((len(appels), r["status"], r["step_id"]), (2, "done", "done"))
        self.assertIn("réparé", r["message"])
        self.assertIn("ZeroDivisionError", appels[0])

    def test_abandonne_apres_trois_corrections(self):
        appels, r = self._run(repare_au_passage=None)
        self.assertEqual((len(appels), r["step_id"]), (3, "give_up"))
        self.assertIn("après 3 corrections", r["message"])


if __name__ == "__main__":
    unittest.main()
