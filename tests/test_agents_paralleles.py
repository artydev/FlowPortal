"""Étapes `agent` dans les branches d'une étape `parallel` (agents-paralleles, étapes 04 et 05), avec un faux CSAgent.

Lancement (depuis la racine) :
    py -m unittest discover -s tests -p "test_agents_paralleles.py" -v
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import agents_dedies as ad  # noqa: E402
import csagent_worker as cw  # noqa: E402
import friendly  # noqa: E402
import mcp_server  # noqa: E402
import nodes.agent_node as agent_node  # noqa: E402
import schema  # noqa: E402
from engine import WorkflowEngine  # noqa: E402

COMMANDE = [sys.executable, str(ROOT / "tests" / "fake_csagent.py")]


def etape(branches, options="", suite=""):
    """Étape parallel « p » ; branches : {nom: instruction de l'agent, ou dictionnaire complet de la branche}."""
    branches = {n: b if isinstance(b, dict) else {"type": "agent", "prompt": b} for n, b in branches.items()}
    lignes = "".join(f"      {n}: {json.dumps(b, ensure_ascii=False)}\n" for n, b in branches.items())
    return f"name: w\nsteps:\n  - id: p\n    type: parallel\n{options}    branches:\n{lignes}{suite}"


class Base(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dossier = Path(tmp.name).resolve()
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.dossier)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CSAGENT_", "CSFLOW_", "FAKE_"))}
        for patch in (mock.patch.dict(os.environ, {**env, "FAKE_SUIVI": str(self.dossier / "suivi.txt")}, clear=True),
                      mock.patch.object(cw, "find_binary", return_value=COMMANDE),
                      # le CSAgent principal : personne n'écoute, une branche qui l'appellerait échouerait
                      mock.patch.dict(agent_node._settings, {"url": "http://localhost:9", "key": "principal"})):
            patch.start()
            self.addCleanup(patch.stop)

    def lancer(self, texte, **kwargs):
        """(moteur, événements, résultat, texte affiché)."""
        (self.dossier / "w.yaml").write_text(texte, encoding="utf-8")
        evenements, sortie = [], io.StringIO()
        kwargs.setdefault("event_callback", evenements.append)
        with contextlib.redirect_stdout(sortie):
            moteur = WorkflowEngine(str(self.dossier / "w.yaml"), **kwargs)
            resultat = moteur.run()
        return moteur, evenements, resultat, sortie.getvalue()

    def suivi(self) -> list:
        fichier = self.dossier / "suivi.txt"
        return [json.loads(x) for x in fichier.read_text(encoding="utf-8").splitlines()] if fichier.exists() else []

    def restes(self) -> list:
        """Extensions des fichiers laissés par les agents ; un processus encore vivant fait échouer le test."""
        for ligne in self.suivi():
            self.assertFalse(ad.naissance(ligne["pid"]), "un agent tourne encore")
        dossier = self.dossier / "tmp" / "agents"
        return sorted(p.suffix for p in dossier.iterdir()) if dossier.exists() else []


class ExecutionTests(Base):
    """04.01 et 04.02."""

    def test_trois_agents_puis_une_synthese(self):
        verrou = threading.Barrier(3)             # les trois questions se croisent : sinon l'attente échoue
        vrai = agent_node._echange

        def echange(*a):
            verrou.wait(20)
            return vrai(*a)

        with mock.patch.object(agent_node, "_echange", echange):
            _, ev, r, _ = self.lancer(etape({"a": "[réponds A]", "b": "[réponds B]", "c": "[réponds C]"}, suite=
                                            '  - {id: fin, type: end, message: "{{p.a.output}}{{p.b.output}}{{p.c.output}}"}\n'))
        self.assertEqual((r["status"], r["message"]), ("done", "ABC"))
        self.assertEqual(len({s["port"] for s in self.suivi()}), 3)
        self.assertTrue(all(s["lecture_seule"] for s in self.suivi()))
        self.assertEqual({e["step_id"] for e in ev if e["type"] == "step_done"}, {"p", "p/a", "p/b", "p/c", "fin"})
        self.assertEqual(self.restes(), [])

    def test_l_instruction_recoit_les_variables(self):
        texte = etape({"a": "[réponds {{sujet}}]"}).replace("steps:", "inputs: {sujet: Lyon}\nsteps:", 1)
        self.assertEqual(self.lancer(texte)[0].ctx["p"]["a"]["output"], "Lyon")

    def test_reponse_structuree(self):
        """Une réponse non conforme est redemandée au même agent."""
        branche = {"type": "agent", "prompt": "[réponds rien] [puis {\"gravite\": 3}]",
                   "output_schema": {"required": ["gravite"], "properties": {"gravite": {"type": "integer"}}}}
        moteur, _, r, _ = self.lancer(etape({"a": branche}, suite='  - {id: fin, type: end, message: "{{p.a.data.gravite}}"}\n'))
        self.assertEqual((r["status"], r["message"]), ("done", "3"))
        self.assertEqual(len(self.suivi()), 4)
        self.assertEqual(len({s["pid"] for s in self.suivi()}), 1)

    def test_terminal(self):
        """Sans interface, chaque ligne dit de quelle branche elle vient."""
        sortie = self.lancer(etape({"a": "[réponds bonjour]"}), event_callback=None)[3]
        self.assertRegex(sortie, r"\[p/a\].*💭 bonjour")


class LimiteTests(Base):
    """04.03."""

    def maximum(self) -> int:
        en_cours = maximum = 0
        for s in self.suivi():
            en_cours += 1 if s["quoi"] == "début" else -1
            maximum = max(maximum, en_cours)
        return maximum

    def test_trois_agents_au_plus(self):
        for options in ("", "    max_workers: 5\n"):
            with self.subTest(options):
                (self.dossier / "suivi.txt").unlink(missing_ok=True)
                _, _, r, _ = self.lancer(etape({f"a{i}": "[attends 0.4]" for i in range(5)}, options))
                self.assertEqual(r["status"], "done")
                self.assertEqual(len(self.suivi()), 10)
                self.assertLessEqual(self.maximum(), 3)

    def test_max_workers_plus_petit(self):
        self.lancer(etape({f"a{i}": "[attends 0.2]" for i in range(3)}, "    max_workers: 1\n"))
        self.assertEqual(self.maximum(), 1)

    def test_les_autres_branches_n_attendent_pas_les_agents(self):
        """Quatre agents puis un message : il passe devant l'agent qui attend son tour."""
        branches = {**{f"a{i}": "[attends 1]" for i in range(4)}, "note": {"type": "log", "message": "x"}}
        _, ev, r, _ = self.lancer(etape(branches))
        debuts = [e["step_id"] for e in ev if e["type"] == "step_start" and "/" in e["step_id"]]
        self.assertEqual(r["status"], "done")
        self.assertEqual(debuts[-1], "p/a3")
        self.assertIn("p/note", debuts[:4])


class EchecTests(Base):
    """04.04."""

    def test_les_autres_agents_continuent(self):
        moteur, _, r, _ = self.lancer(etape({"a": "[réponds A]", "ko": "[erreur quota épuisé]", "c": "[attends 0.5] [réponds C]"}))
        self.assertEqual((r["status"], r["message"]), ("error", "1 branche en échec sur 3 : ko (quota épuisé)"))
        self.assertEqual((moteur.ctx["p"]["a"]["output"], moteur.ctx["p"]["c"]["output"]), ("A", "C"))
        self.assertEqual(self.restes(), [".log"])                  # le journal de l'agent en échec, et lui seul

    def test_continue_on_error(self):
        r = self.lancer(etape({"a": "[réponds A]", "ko": "[erreur non]"}, "    continue_on_error: true\n",
                              '  - {id: fin, type: end, message: "{{p.a.output}} {{p.ko.status}} {{p.output}}"}\n'))[2]
        self.assertEqual((r["status"], r["message"]), ("done", "A error 1 branche en échec sur 2 : ko (non)"))

    def test_agent_qui_meurt_ou_coupe(self):
        """Une réponse incomplète n'est jamais prise pour une réponse."""
        moteur = self.lancer(etape({"mort": "[meurs]", "coupe": "[coupe]"}))[0]
        self.assertEqual({b: moteur.ctx["p"][b]["status"] for b in ("mort", "coupe")}, {"mort": "error", "coupe": "error"})
        self.assertIn("s'est arrêté pendant la question (code 7)", moteur.ctx["p"]["mort"]["output"])
        self.assertIn("plus de mémoire", moteur.ctx["p"]["mort"]["output"])
        self.assertIn("coupé la connexion", moteur.ctx["p"]["coupe"]["output"])

    def test_connexion_coupee_net(self):
        """Sous Windows, un processus tué coupe la connexion par une exception : le journal est gardé quand même."""
        with mock.patch.object(agent_node, "_echange", side_effect=ConnectionResetError("10054")):
            moteur = self.lancer(etape({"a": "x"}))[0]
        self.assertEqual(moteur.ctx["p"]["a"], {"output": "ConnectionResetError : 10054", "status": "error"})
        self.assertEqual(self.restes(), [".log"])

    def test_csagent_absent_ou_trop_ancien(self):
        for preparer, attendu in ((mock.patch.object(cw, "find_binary", return_value=None), "CSAgent est introuvable"),
                                  (mock.patch.dict(os.environ, FAKE_ANCIEN="1"), "CSAgent est trop ancien"),
                                  (mock.patch.dict(os.environ, FAKE_MODE="crash"), "CSAgent s'est arrêté au démarrage")):
            with self.subTest(attendu), preparer, mock.patch.object(ad, "_sait_lire_seulement", set()):
                moteur = self.lancer(etape({"a": "x"}))[0]
                sortie = moteur.ctx["p"]["a"]["output"]
                self.assertTrue(sortie.startswith(attendu), sortie)
                explication = friendly.explain_failure(moteur.ctx["p"]["output"])
                self.assertEqual((explication["kind"], explication["fixable"]), ("agent_dedie", False))
        self.assertEqual(self.suivi(), [])                         # aucune question posée

    def test_version_verifiee_une_seule_fois(self):
        os.environ["FAKE_AIDES"] = str(self.dossier / "aides.txt")
        with mock.patch.object(ad, "_sait_lire_seulement", set()):
            self.lancer(etape({n: "x" for n in "abc"}))
        self.assertEqual((self.dossier / "aides.txt").read_text(encoding="utf-8"), "aide\n")


class ArretTests(Base):
    """04.05."""

    def test_arreter(self):
        stop = threading.Event()
        instants = []

        def quand_ils_travaillent():
            fin = time.monotonic() + 20
            while len(self.suivi()) < 3 and time.monotonic() < fin:
                time.sleep(0.05)
            instants.append(time.monotonic())
            stop.set()

        threading.Thread(target=quand_ils_travaillent, daemon=True).start()
        _, ev, r, _ = self.lancer(etape({n: "[attends 60]" for n in "abcd"}), cancel=stop)
        self.assertLess(time.monotonic() - instants[0], 3)
        self.assertEqual(r["status"], "cancelled")
        self.assertEqual(len(self.suivi()), 3)                     # le quatrième n'a jamais démarré
        self.assertEqual([e for e in ev if e["type"] == "step_error"], [])
        self.assertEqual(self.restes(), [])

    def test_reprise_sans_accord(self):
        """Un agent en lecture seule n'a rien pu modifier : l'étape est refaite sans demander."""
        import sauvegarde
        branche = {"id": "p", "type": "parallel", "branches": {"a": {"type": "agent", "prompt": "x"}}}
        self.assertFalse(sauvegarde.non_rejouable(branche, self.dossier))
        branche["branches"]["b"] = {"type": "shell", "cmd": "x"}
        self.assertTrue(sauvegarde.non_rejouable(branche, self.dossier))
        self.assertTrue(sauvegarde.non_rejouable({"id": "a", "type": "agent", "prompt": "x"}, self.dossier))


class SuiviTests(Base):
    """05.01 et 05.03."""

    TROIS = {n: f"[pense je regarde {n}] [outil {n}.py] [attends 0.3] [réponds {n.upper()}]" for n in "abc"}

    def test_chaque_reflexion_porte_le_nom_de_sa_branche(self):
        fils, recus = set(), []

        def recevoir(ev):
            fils.add(threading.get_ident())
            recus.append(ev)

        sortie = self.lancer(etape(self.TROIS), event_callback=recevoir)[3]
        for n in "abc":
            agent = [e for e in recus if e["type"].startswith("agent_") and e["step_id"] == f"p/{n}"]
            self.assertEqual([(e["type"], e["parent"]) for e in agent],
                             [("agent_thought", "p"), ("agent_call", "p"), ("agent_thought", "p")])
            self.assertEqual((agent[0]["data"], agent[2]["data"]), (f"je regarde {n}", n.upper()))
            siens = [e["type"] for e in recus if e.get("step_id") == f"p/{n}"]
            self.assertEqual((siens[0], siens[-1]), ("step_start", "step_done"))
        self.assertEqual(fils, {threading.get_ident()})            # tout vient du fil du moteur
        self.assertNotIn("💭", sortie)                             # ces réflexions ne vont plus dans la console

    def test_les_reflexions_arrivent_pendant_le_travail(self):
        """Les trois agents attendent encore quand leurs réflexions sont reçues."""
        recus = self.lancer(etape(self.TROIS))[1]
        premiere_fin = next(i for i, e in enumerate(recus) if e["type"] == "step_done")
        self.assertEqual({e["step_id"] for e in recus[:premiere_fin] if e["type"] == "agent_call"}, {"p/a", "p/b", "p/c"})

    def test_dans_un_sous_workflow(self):
        """L'étape parallel est dans un sous-workflow : l'id donne tout le chemin."""
        (self.dossier / "v.yaml").write_text(etape({"a": "[réponds A]"}), encoding="utf-8")
        recus = self.lancer("name: w\nsteps:\n  - {id: v, type: workflow, path: v.yaml}\n")[1]
        self.assertEqual([(e["step_id"], e["parent"]) for e in recus if e["type"] == "agent_thought"], [("v/p/a", "v/p")])

    def test_historique_du_portail(self):
        """Les réflexions ne changent rien à l'enregistrement du lancement."""
        import portal
        dossier = self.dossier / "workflows"
        dossier.mkdir()
        (dossier / "w.yaml").write_text(etape(self.TROIS), encoding="utf-8")
        rec = portal.Portal(dossier, self.dossier / "historique.json").recorder("w.yaml", {})
        self.lancer(etape(self.TROIS), event_callback=rec.on_event)
        enregistre = rec.finish()
        self.assertEqual([(s["id"], s["status"], s["output"]) for s in enregistre["steps"][0]["children"]],
                         [("p/a", "ok", "A"), ("p/b", "ok", "B"), ("p/c", "ok", "C")])

    def test_mcp_une_reflexion_par_branche_en_cours(self):
        run, etats = mcp_server.Run("w.yaml"), []

        def recevoir(ev):
            run.on_event(ev)
            etats.append(run.snapshot())

        self.lancer(etape(self.TROIS), event_callback=recevoir)
        vues = [{s["id"]: s["last_thought"] for s in e["steps"] if "last_thought" in s} for e in etats]
        self.assertIn({f"p/{n}": f"je regarde {n}" for n in "abc"}, vues)
        for etat, vue in zip(etats, vues):
            en_cours = {s["id"] for s in etat["steps"] if s["status"] == "running"}
            self.assertLessEqual(set(vue), en_cours)               # une branche finie n'en a plus
            self.assertEqual("agent_last_thought" in etat, bool(vue) and etat["status"] == "running")
        run.finish()
        self.assertNotIn("agent_last_thought", run.snapshot())

    def test_mcp_un_seul_agent(self):
        """Une étape agent ordinaire : `agent_last_thought`, comme avant."""
        run = mcp_server.Run("w.yaml")
        run.on_event({"type": "step_start", "step_id": "a", "step_type": "agent"})
        run.on_event({"type": "agent_thought", "step_id": "a", "data": "je lis"})
        self.assertEqual(run.snapshot()["agent_last_thought"], "je lis")
        run.on_event({"type": "step_done", "step_id": "a", "output": "x"})
        run.on_event({"type": "step_start", "step_id": "b", "step_type": "agent"})
        self.assertNotIn("agent_last_thought", run.snapshot())


class ControleTests(Base):
    """04.06."""

    def une(self, branches, options="", suite=""):
        (probleme,) = schema.check(etape(branches, options, suite))
        return probleme

    def test_permis(self):
        self.assertEqual(schema.check(etape({"a": "x", "b": {"type": "agent", "prompt": "x", "timeout": 60}})), [])

    def test_cles_refusees(self):
        for cle in ("csagent_url", "csagent_key"):
            niveau, ligne, message = self.une({"a": "x", "b": {"type": "agent", "prompt": "x", cle: "y"}})
            self.assertEqual((niveau, ligne), ("error", 7))
            self.assertIn(f"« {cle} » n'est pas possible", message)
        self.assertEqual(self.une({"a": {"type": "agent", "prompt": "x", "auto_confirm": True}})[0], "warn")

    def test_output_schema(self):
        niveau, ligne, message = self.une({"a": {"type": "agent", "prompt": "x", "output_schema": {
            "properties": {"n": {"type": "entier"}}}}})
        self.assertEqual((niveau, ligne), ("error", 6))
        self.assertIn("branche a", message)

    def test_trop_d_agents_demandes(self):
        niveau, ligne, message = self.une({f"a{i}": "x" for i in range(4)}, "    max_workers: 4\n")
        self.assertEqual((niveau, ligne), ("warn", 5))
        self.assertIn("3 agents au plus", message)

    def test_boucle_sans_limite(self):
        boucle = "    next: p\n"
        niveau, ligne, message = self.une({"a": "x"}, boucle)
        self.assertEqual((niveau, ligne), ("warn", 3))
        self.assertIn("max_visits", message)
        self.assertEqual(schema.check(etape({"a": {"type": "log", "message": "x"}}, boucle)), [])

    def test_sous_workflow_avec_agent(self):
        (self.dossier / "v.yaml").write_text("name: v\nsteps:\n  - {id: x, type: agent, prompt: x}\n", encoding="utf-8")
        texte = etape({"a": {"type": "workflow", "path": "v.yaml"}})
        (niveau, ligne, message), = schema.check_sous_workflows(texte, self.dossier)
        self.assertEqual((niveau, ligne), ("error", 6))
        self.assertIn("étape agent", message)

    def test_sous_workflow_qui_contient_l_etape_parallel(self):
        """Appelé par une étape ordinaire, il fait travailler ses agents en même temps."""
        (self.dossier / "v.yaml").write_text(etape({"a": "[réponds A]", "b": "[réponds B]"}), encoding="utf-8")
        moteur, _, r, _ = self.lancer("name: w\nsteps:\n  - {id: v, type: workflow, path: v.yaml}\n")
        self.assertEqual(r["status"], "done")
        self.assertEqual(moteur.ctx["v"]["steps"]["p"]["b"]["output"], "B")


if __name__ == "__main__":
    unittest.main()
