"""Tests de l'étape `parallel` : des étapes indépendantes exécutées en même temps (evolution-graphe, étape 08).

Lancement (depuis la racine) :
    py -m unittest discover -s tests -p "test_parallele.py" -v
"""

import contextlib
import io
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import friendly  # noqa: E402
import schema  # noqa: E402
from engine import WorkflowEngine  # noqa: E402
from nodes import REGISTRY  # noqa: E402
from portal import Portal  # noqa: E402


def etape(branches, options="", suite=""):
    """Workflow avec une étape parallel « p » ; branches : {nom: "type: …, …"} (contenu d'un dictionnaire YAML)."""
    lignes = "".join(f"      {nom}: {{{contenu}}}\n" for nom, contenu in branches.items())
    return f"name: w\nsteps:\n  - id: p\n    type: parallel\n{options}    branches:\n{lignes}{suite}"


def dire(texte):
    return f"type: transform, expression: \"'{texte}'\""


class Base(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dossier = Path(self._tmp.name).resolve()

    def lancer(self, texte, **kwargs):
        """(moteur, événements, résultat) ; les événements sont complétés par le fil qui les a émis (« _fil »)."""
        (self.dossier / "w.yaml").write_text(texte, encoding="utf-8")
        evenements = []
        moteur = WorkflowEngine(str(self.dossier / "w.yaml"), event_callback=lambda ev: evenements.append(
            {**ev, "_fil": threading.current_thread()}), **kwargs)
        return moteur, evenements, moteur.run()

    def remplacer(self, **noeuds):
        """Remplace des nœuds le temps du test."""
        patch = mock.patch.dict(REGISTRY, noeuds)
        patch.start()
        self.addCleanup(patch.stop)


class ExecutionTests(Base):
    """08.01, 08.02 et 08.07 : résultats, simultanéité et max_workers."""

    def test_resultats_dans_l_ordre_du_yaml(self):
        moteur, _, r = self.lancer(etape({"lente": "type: python, code: \"import time; time.sleep(0.4); print('L')\"",
                                          "vite": dire("V")},
                                         suite="  - id: fin\n    type: end\n    message: \"{{p.lente.output}}{{p.vite.output}} {{p.lente.returncode}}\"\n"))
        self.assertEqual((r["status"], r["message"]), ("done", "LV 0"))
        self.assertEqual(moteur.ctx["p"]["output"], "2 branches terminées : lente, vite")

    def simultanees(self, branches, options=""):
        """Plus grand nombre de branches vues en même temps."""
        verrou, en_cours, maximum = threading.Lock(), [0], [0]

        def noeud(params):
            with verrou:
                en_cours[0] += 1
                maximum[0] = max(maximum[0], en_cours[0])
            time.sleep(0.1)
            with verrou:
                en_cours[0] -= 1
            return {"output": "", "status": "ok"}

        self.remplacer(shell=noeud)
        r = self.lancer(etape({f"b{i}": "type: shell, cmd: x" for i in range(branches)}, options))[2]
        self.assertEqual(r["status"], "done")
        return maximum[0]

    def test_quatre_au_plus_par_defaut(self):
        self.assertEqual(self.simultanees(6), 4)

    def test_max_workers(self):
        self.assertEqual(self.simultanees(6, "    max_workers: 6\n"), 6)
        self.assertEqual(self.simultanees(3, "    max_workers: 1\n"), 1)
        self.assertEqual(self.simultanees(2, "    max_workers: 50\n"), 2)

    def test_sorties_inserees_une_seule_fois(self):
        """Un {{…}} ou du code venu de la sortie d'une étape reste du texte dans une branche, comme ailleurs."""
        piege = "name: w\ninputs: {secret: S3CRET, piege: \"{{secret}}' + str(6*7) + '\"}\nsteps:\n" + etape(
            {"t": "type: transform, expression: \"'{{piege}}'\"", "l": "type: log, message: \"{{piege}}\""}).split("steps:\n")[1]
        ctx = self.lancer(piege)[0].ctx
        attendu = "{{secret}}' + str(6*7) + '"
        self.assertEqual((ctx["p"]["t"]["output"], ctx["p"]["l"]["output"]), (attendu, attendu))

    def test_bac_a_sable_applique_a_chaque_branche(self):
        dehors = self.dossier / "dehors.txt"
        moteur, _, r = self.lancer(etape({"a": f"type: file_write, path: \"{dehors.as_posix()}\", content: x"}),
                                   sandbox_roots=[self.dossier / "output"])
        self.assertEqual(r["status"], "error")
        self.assertIn("Accès refusé", moteur.ctx["p"]["a"]["output"])
        self.assertFalse(dehors.exists())


class ErreursTests(Base):
    """08.03 : échec d'une branche."""

    def test_les_autres_branches_vont_au_bout(self):
        moteur, _, r = self.lancer(etape({"ko": "type: python, code: \"raise SystemExit('disque plein')\"",
                                          "lente": "type: python, code: \"import time; time.sleep(0.5); print('fait')\""}))
        self.assertEqual((r["status"], r["message"]), ("error", "1 branche en échec sur 2 : ko (disque plein)"))
        self.assertEqual(moteur.ctx["p"]["lente"]["output"], "fait")

    def test_exception_d_un_noeud(self):
        """Une exception arrête le lancement d'une étape simple ; dans une branche, elle n'emporte pas les autres."""
        moteur, _, r = self.lancer(etape({"ko": "type: http_get, url: pas-une-url", "ok": dire("A")}))
        self.assertEqual(r["status"], "error")
        self.assertIn("ValueError", moteur.ctx["p"]["ko"]["output"])
        self.assertEqual(moteur.ctx["p"]["ok"]["output"], "A")

    def test_continue_on_error_et_next_if(self):
        texte = etape({"ko": "type: python, code: \"raise SystemExit(1)\"", "ok": dire("A")}, "    continue_on_error: true\n"
                      "    next_if: [{when: {\"==\": [{var: p.ko.status}, error]}, goto: secours}]\n",
                      "  - {id: normal, type: end, message: normal}\n  - {id: secours, type: end, message: \"secours {{p.ok.output}}\"}\n")
        self.assertEqual(self.lancer(texte)[2]["message"], "secours A")


class ArretTests(Base):
    """08.05 : arrêt pendant les branches, et reprise."""

    LENT = "type: python, code: \"import time; time.sleep(20)\""

    def test_branches_en_cours_tuees_et_suivantes_non_demarrees(self):
        stop = threading.Event()
        threading.Timer(0.5, stop.set).start()
        t0 = time.time()
        moteur, ev, r = self.lancer(etape({"a": self.LENT, "b": self.LENT, "c": dire("C")}, "    max_workers: 2\n"), cancel=stop)
        self.assertLess(time.time() - t0, 5)
        self.assertEqual((r["status"], r["step_id"]), ("cancelled", "p"))
        self.assertEqual({e["step_id"] for e in ev if e["type"] == "step_start"}, {"p", "p/a", "p/b"})
        self.assertEqual([e for e in ev if e["type"] == "step_error"], [])       # interrompue n'est pas « en échec »
        self.assertEqual(moteur.ctx["p"]["c"]["status"], "error")

    def test_ctrl_c_arrete_les_scripts(self):
        """Ctrl+C dans un terminal (exception dans le fil du moteur) : les scripts des branches ne continuent pas seuls."""
        vus = []

        def noeud(params):
            while not params["_cancel"].is_set():
                time.sleep(0.02)
            vus.append("arrêtée")
            return {"output": "", "status": "error"}

        self.remplacer(shell=noeud)
        (self.dossier / "w.yaml").write_text(etape({"a": "type: shell, cmd: x", "b": "type: shell, cmd: x"}), encoding="utf-8")

        def interrompre(ev):
            if ev.get("step_id") == "p/b":
                raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            WorkflowEngine(str(self.dossier / "w.yaml"), event_callback=interrompre).run()
        self.assertEqual(vus, ["arrêtée", "arrêtée"])

    def test_reprise_refait_toute_l_etape(self):
        """Étape interrompue : reprise directe si ses branches ne font que lire, accord demandé sinon."""
        sauvegardes = self.dossier / "s"
        for contenu, accord in (("type: http_get, url: x", False), ("type: http_post, url: x", True)):
            with self.subTest(contenu):
                stop, essais = threading.Event(), []

                def noeud(params):
                    essais.append(1)
                    if len(essais) == 1:
                        stop.set()
                        return {"output": "", "status": "error"}
                    return {"output": "R", "status": "ok"}

                self.remplacer(http_get=noeud, http_post=noeud)
                texte = etape({"a": contenu, "b": dire("B")}, suite="  - {id: fin, type: end, message: \"{{p.a.output}}{{p.b.output}}\"}\n")
                moteur = self.lancer(texte, cancel=stop, checkpoint_dir=sauvegardes)[0]
                reprendre = {"checkpoint_dir": sauvegardes, "resume_from": moteur.run_id}
                if accord:
                    self.assertIn("avait commencé", self.lancer(texte, **reprendre)[2]["message"])
                    reprendre["resume_force"] = True
                self.assertEqual(self.lancer(texte, **reprendre)[2]["message"], "RB")


class ControleTests(Base):
    """08.04 : contrôle par --check."""

    def problemes(self, branches, options=""):
        return [(n, m) for n, _, m in schema.check(etape(branches, options))]

    def une(self, branches, options=""):
        (niveau, message), = self.problemes(branches, options)
        return niveau, message

    def test_types_interdits(self):
        for t in ("human_approval", "user_input", "route", "parallel", "end"):
            with self.subTest(t):
                niveau, message = self.une({"a": f"type: {t}"})
                self.assertEqual(niveau, "error")
                self.assertIn(f"branche a : type {t} interdit", message)

    def test_cles_d_une_branche(self):
        self.assertIn("paramètre obligatoire « url » manquant", self.une({"a": "type: http_get"})[1])
        self.assertIn("vouliez-vous dire « http_get »", self.une({"a": "type: http_gte, url: x"})[1])
        niveau, message = self.une({"a": "type: http_get, url: x, timeuot: 3"})
        self.assertEqual(niveau, "warn")
        self.assertIn("« timeout »", message)
        for cle in ("skip_if: \"True\"", "next: p", "continue_on_error: true", "set: {}", "max_visits: 2"):
            with self.subTest(cle):               # ignorée en silence, une condition ferait exécuter ce qu'on voulait sauter
                self.assertEqual(self.une({"a": "type: log, message: x, " + cle})[0], "error")
        self.assertEqual(self.problemes({"a": "type: log, message: x, description: Dit x"}), [])

    def test_noms_de_branche(self):
        for nom in ("output", "status", "visits", "1", "a.b", "a/b", "yes"):
            with self.subTest(nom):
                self.assertEqual(self.une({nom: dire("x")})[0], "error")
        self.assertEqual(self.problemes({"météo-paris_2": dire("x")}), [])

    def test_max_workers(self):
        for valeur in ("0", "-1", "true", "deux", "2.5"):
            with self.subTest(valeur):
                self.assertEqual(self.une({"a": dire("x")}, f"    max_workers: {valeur}\n")[0], "error")

    def test_branches_mal_ecrites(self):
        for texte in ("[]", "texte", "{a: texte}", "{a: {url: x}}"):
            with self.subTest(texte):
                issues = schema.check(f"name: w\nsteps:\n  - id: p\n    type: parallel\n    branches: {texte}\n")
                self.assertEqual([n for n, _, _ in issues], ["error"])

    def test_ligne_de_la_branche(self):
        self.assertEqual([ligne for _, ligne, _ in schema.check(etape({"a": dire("x"), "b": "type: route"}))], [7])

    def test_resultat_d_une_autre_branche(self):
        niveau, message = self.une({"a": dire("x"), "b": "type: log, message: \"{{p.a.output}}\""})
        self.assertEqual(niveau, "warn")
        self.assertIn("ne voit pas le résultat des autres", message)

    def test_messages_pour_non_techniciens(self):
        self.assertIn("étape à part", friendly.friendly_problem(self.une({"a": "type: route"})[1]))
        self.assertIn("en même temps", friendly.friendly_problem(self.une({"a": "type: http_get"})[1]))

    def test_schema_json(self):
        variante = next(v for v in schema.json_schema()["properties"]["steps"]["items"]["oneOf"] if v["title"] == "parallel")
        permises = {v["title"]: v for v in variante["properties"]["branches"]["additionalProperties"]["oneOf"]}
        self.assertNotIn("route", permises)
        self.assertEqual(set(permises["agent"]["properties"]),      # ni csagent_url ni csagent_key : l'agent est dédié
                         {"type", "description", "prompt", "timeout", "auto_confirm", "output_schema"})
        self.assertEqual(set(permises["http_get"]["properties"]), {"type", "description", "url", "headers", "timeout"})
        self.assertEqual(permises["http_get"]["required"], ["type", "url"])


class EvenementsTests(Base):
    """08.06 : événements, historique et portail."""

    def portail(self):
        return Portal(self.dossier, self.dossier / "runs.jsonl", base_dir=self.dossier)

    def test_evenements_dans_le_fil_du_moteur(self):
        """L'interface (eel) et l'historique ne reçoivent jamais deux événements à la fois."""
        _, ev, _ = self.lancer(etape({f"b{i}": "type: python, code: \"print(1)\"" for i in range(4)}))
        self.assertEqual({e["_fil"] for e in ev}, {threading.current_thread()})
        self.assertEqual({e["parent"] for e in ev if "/" in str(e.get("step_id"))}, {"p"})
        types = [e["type"] for e in ev]
        self.assertLess(types.index("branches_start"), types.index("step_done"))

    def enregistrer(self, texte, **kwargs):
        (self.dossier / "w.yaml").write_text(texte, encoding="utf-8")
        rec = self.portail().recorder("w.yaml")
        WorkflowEngine(str(self.dossier / "w.yaml"), event_callback=rec.on_event, **kwargs).run()
        return rec.finish()

    def test_historique(self):
        rec = self.enregistrer(etape({"a": "type: transform, description: Dit A, expression: \"'A'\"",
                                      "ko": "type: python, code: \"raise SystemExit('non')\""}))
        self.assertEqual((rec["status"], rec["path"]), ("error", ["p"]))
        self.assertEqual([(s["id"], s["label"], s["status"], s["output"]) for s in rec["steps"][0]["children"]],
                         [("p/a", "Dit A", "ok", "A"), ("p/ko", "ko", "error", "non")])

    def test_historique_apres_un_arret(self):
        stop = threading.Event()
        threading.Timer(0.4, stop.set).start()
        rec = self.enregistrer(etape({"a": ArretTests.LENT, "b": dire("B")}, "    max_workers: 1\n"), cancel=stop)
        self.assertEqual(rec["status"], "cancelled")
        self.assertEqual([s["status"] for s in rec["steps"][0]["children"]], ["cancelled", "notrun"])

    def test_dans_un_sous_workflow(self):
        (self.dossier / "enfant.yaml").write_text(etape({"a": dire("A")}), encoding="utf-8")
        rec = self.enregistrer("name: w\nsteps:\n  - {id: appel, type: workflow, path: enfant.yaml}\n")
        self.assertEqual(rec["steps"][0]["children"][0]["children"][0]["id"], "appel/p/a")

    def test_fichiers_ecrits(self):
        ecrire = "type: file_write, content: x, path: \"%s\""
        chemins = [(self.dossier / nom).as_posix() for nom in ("a.txt", "dossier")]
        (self.dossier / "dossier").mkdir()        # écriture impossible : pas dans la liste
        rec = self.enregistrer(etape({"a": ecrire % chemins[0], "b": ecrire % chemins[1]}))
        self.assertEqual([f["path"] for f in rec["files"]], chemins[:1])

    def test_carte_et_controles_du_portail(self):
        portail = self.portail()
        texte = etape({"outil": "type: mcp_call, server: absent, tool: t", "f": "type: file_write, path: ../x.txt, content: x"})
        (self.dossier / "w.yaml").write_text(texte, encoding="utf-8")
        carte = portail.card("w.yaml")
        self.assertEqual((carte["tags"]["mcp"], carte["ready"], len(carte["steps"])), (True, False, 1))
        (probleme,) = portail.sandbox_issues(texte)
        self.assertEqual(probleme["line"], 7)
        self.assertIn("« p/f »", probleme["message"])


class SousWorkflowTests(Base):
    """Branches de type workflow."""

    VILLE = """name: v
inputs: {ville: x}
steps:
  - {id: lire, type: transform, expression: "'{{ville}}'.upper()"}
  - {id: ecrire, type: log, message: "[{{lire.output}}]"}
  - {id: fin, type: end, message: "{{lire.output}}!"}
"""

    def ecrire(self, **fichiers):
        for nom, texte in fichiers.items():
            (self.dossier / f"{nom}.yaml").write_text(texte, encoding="utf-8")

    @staticmethod
    def appels(*noms, fichier="v.yaml"):
        return {n: f"type: workflow, path: {fichier}, inputs: {{ville: {n}}}" for n in noms}

    def test_sorties(self):
        self.ecrire(v=self.VILLE)
        moteur, _, r = self.lancer(etape(self.appels("lyon", "lille"), suite="  - {id: f, type: end, message: \"{{p.lyon.output}} {{p.lille.steps.lire.output}}\"}\n"))
        self.assertEqual((r["status"], r["message"]), ("done", "LYON! LILLE"))

    def test_evenements_et_historique(self):
        self.ecrire(v=self.VILLE)
        texte = etape(self.appels("a", "b", "c", "d"))
        _, ev, _ = self.lancer(texte)
        self.assertEqual({e["_fil"] for e in ev}, {threading.current_thread()})
        self.assertEqual({e["parent"] for e in ev if e.get("step_id") == "p/a/lire"}, {"p/a"})
        self.assertEqual([e["type"] for e in ev].count("workflow_done"), 1)
        rec = Portal(self.dossier, self.dossier / "runs.jsonl", base_dir=self.dossier).recorder("w.yaml")
        for e in ev:
            rec.on_event(e)
        rec = rec.finish()
        self.assertEqual((rec["status"], rec["path"]), ("ok", ["p"]))
        self.assertEqual([[(s["id"], s["status"]) for s in b["children"]] for b in rec["steps"][0]["children"]][1],
                         [("p/b/lire", "ok"), ("p/b/ecrire", "ok"), ("p/b/fin", "ok")])

    def test_fichiers_ecrits(self):
        chemin = (self.dossier / "x.txt").as_posix()
        self.ecrire(v=f"name: v\nsteps:\n  - {{id: e, type: file_write, path: \"{chemin}\", content: x}}\n",
                    w=etape({"a": "type: workflow, path: v.yaml"}))
        rec = Portal(self.dossier, self.dossier / "runs.jsonl", base_dir=self.dossier).recorder("w.yaml")
        WorkflowEngine(str(self.dossier / "w.yaml"), event_callback=rec.on_event).run()
        self.assertEqual([f["path"] for f in rec.finish()["files"]], [chemin])

    def test_echec_d_un_sous_workflow(self):
        self.ecrire(v=self.VILLE, ko="name: ko\nsteps:\n  - {id: x, type: python, code: \"raise SystemExit('panne')\"}\n")
        r = self.lancer(etape({**self.appels("lyon"), "ko": "type: workflow, path: ko.yaml"}))[2]
        self.assertEqual((r["status"], r["message"]), ("error", "1 branche en échec sur 2 : ko (panne)"))

    def test_arret_et_reprise(self):
        lent = "name: l\nsteps:\n  - {id: x, type: python, code: \"import time; time.sleep(20)\"}\n  - {id: y, type: log, message: y}\n"
        self.ecrire(v=lent)
        stop, t0 = threading.Event(), time.time()
        threading.Timer(0.6, stop.set).start()
        texte = etape(self.appels("a", "b"))
        moteur, ev, r = self.lancer(texte, cancel=stop, checkpoint_dir=self.dossier / "s")
        self.assertLess(time.time() - t0, 5)
        self.assertEqual(r["status"], "cancelled")
        self.assertNotIn("p/a/y", [e.get("step_id") for e in ev])
        r = self.lancer(texte, checkpoint_dir=self.dossier / "s", resume_from=moteur.run_id)[2]
        self.assertIn("avait commencé", r["message"])               # le script des sous-workflows a pu agir

    def test_ctrl_c_arrete_les_sous_workflows(self):
        self.ecrire(v="name: l\nsteps:\n  - {id: x, type: shell, cmd: x}\n", w=etape(self.appels("a", "b")))
        vus, prets = [], threading.Barrier(2)

        def noeud(params):
            prets.wait(5)
            while not params["_cancel"].is_set():
                time.sleep(0.02)
            vus.append(1)
            return {"output": "", "status": "error"}

        self.remplacer(shell=noeud)
        demarres = []

        def interrompre(ev):
            if ev["type"] == "step_start" and str(ev.get("step_id")).endswith("/x"):
                demarres.append(1)
                if len(demarres) == 2:
                    raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            WorkflowEngine(str(self.dossier / "w.yaml"), event_callback=interrompre).run()
        self.assertEqual(len(vus), 2)

    def test_types_exclusifs_refuses_avant_et_pendant(self):
        """Un sous-workflow qui attend un humain ou CSAgent, même au deuxième niveau."""
        texte = etape(self.appels("a", fichier="milieu.yaml"))
        self.ecrire(w=texte, milieu="name: m\nsteps:\n  - {id: x, type: workflow, path: v.yaml}\n")
        for contenu in ("type: agent, prompt: x", "type: user_input, prompt: x"):
            with self.subTest(contenu):
                self.ecrire(v=f"name: v\nsteps:\n  - {{id: q, {contenu}}}\n")
                (niveau, ligne, message), = schema.check_file(self.dossier / "w.yaml")
                self.assertEqual((niveau, ligne), ("error", 6))
                self.assertIn("branche a : milieu.yaml contient une étape", message)
                _, ev, r = self.lancer(texte)
                self.assertIn("interdite dans une étape parallel", r["message"])
                self.assertNotIn("p/a/x", [e.get("step_id") for e in ev])
        # le même problème, dans une étape parallel d'un sous-workflow
        self.ecrire(parent="name: q\nsteps:\n  - {id: z, type: workflow, path: w.yaml}\n")
        self.assertIn("contient une étape", schema.check_file(self.dossier / "parent.yaml")[0][2])

    def test_controle_de_l_appel(self):
        self.ecrire(v=self.VILLE)
        for contenu, attendu in (("path: absent.yaml", "introuvable"), ("path: w.yaml", "circulaire"),
                                 ("path: \"{{today}}.yaml\"", "{{variable}}"), ("path: v.yaml, inputs: {vile: x}", "« ville »")):
            with self.subTest(contenu):
                self.ecrire(w=etape({"a": f"type: workflow, {contenu}"}))
                issues = schema.check_file(self.dossier / "w.yaml")
                self.assertIn(attendu, issues[0][2])
                self.assertEqual(issues[0][1], 6)

    def test_parallel_dans_le_sous_workflow_d_une_branche(self):
        self.ecrire(v=etape({"x": dire("X"), "y": dire("Y")}, suite="  - {id: f, type: end, message: \"{{p.x.output}}{{p.y.output}}\"}\n"))
        _, ev, r = self.lancer(etape(self.appels("a", "b"), suite="  - {id: f, type: end, message: \"{{p.a.output}}{{p.b.output}}\"}\n"))
        self.assertEqual(r["message"], "XYXY")
        self.assertIn("p/a/p/x", [e.get("step_id") for e in ev])
        self.assertEqual({e["_fil"] for e in ev}, {threading.current_thread()})

    def test_terminal_chaque_ligne_nomme_sa_branche(self):
        self.ecrire(v=self.VILLE, w=etape(self.appels("lyon", "lille")))
        sortie = io.StringIO()
        with contextlib.redirect_stdout(sortie):
            WorkflowEngine(str(self.dossier / "w.yaml")).run()
        for ville in ("lyon", "lille"):
            self.assertRegex(sortie.getvalue(), rf"(?m)^  \[p/{ville}\] .*\[{ville.upper()}\]")


if __name__ == "__main__":
    unittest.main()
