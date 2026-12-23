"""Tests de l'étape `workflow` : un workflow appelé comme une étape (evolution-graphe, étape 04).

Lancement (depuis la racine) :
    py -m unittest discover -s tests -p "test_sous_workflow.py" -v
"""

import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import WorkflowEngine  # noqa: E402

ENFANT = """
name: enfant
inputs:
  nom: monde
steps:
  - id: salut
    type: transform
    expression: "'ok'"
  - id: fin
    type: end
    message: "bonjour {{nom}}"
"""

PARENT = """
name: parent
inputs:
  qui: Alice
steps:
  - id: appel
    type: workflow
    path: enfant.yaml
    inputs:
      nom: "{{qui}}"
  - id: fin
    type: end
    message: "{{appel.output}} / {{appel.steps.salut.output}}"
"""


def charger_mcp_server():
    """Le serveur MCP de la racine (tests/mcp_server.py porte le même nom)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("mcp_server_racine", ROOT / "mcp_server.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Base(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dossier = Path(self._tmp.name).resolve()

    def tearDown(self):
        self._tmp.cleanup()

    def ecrire(self, fichiers):
        for nom, texte in fichiers.items():
            chemin = self.dossier / nom
            chemin.parent.mkdir(parents=True, exist_ok=True)
            chemin.write_text(texte, encoding="utf-8")

    def lancer(self, nom, **kwargs):
        """(moteur, événements, résultat) d'un workflow du dossier de test."""
        evenements, cb = [], kwargs.pop("event_callback", None)

        def collecter(ev):
            evenements.append(ev)
            if cb:
                cb(ev)

        moteur = WorkflowEngine(str(self.dossier / nom), event_callback=collecter, **kwargs)
        return moteur, evenements, moteur.run()

    @staticmethod
    def demarrees(evenements):
        return [e["step_id"] for e in evenements if e["type"] == "step_start"]


class NoeudTests(Base):
    """04.01 : appel et sortie."""

    def test_sortie_et_etapes_de_l_enfant(self):
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": ENFANT})
        moteur, _, r = self.lancer("p.yaml")
        self.assertEqual((r["status"], r["message"]), ("done", "bonjour Alice / ok"))
        self.assertEqual(moteur.ctx["appel"]["status"], "ok")

    def test_sans_inputs_l_enfant_garde_ses_valeurs(self):
        self.ecrire({"p.yaml": "name: p\nsteps:\n  - id: appel\n    type: workflow\n    path: enfant.yaml\n    inputs:\n",
                     "enfant.yaml": ENFANT})
        self.assertEqual(self.lancer("p.yaml")[0].ctx["appel"]["output"], "bonjour monde")

    def test_chemin_relatif_au_dossier_du_parent(self):
        """Chaque niveau part de son propre dossier, pas du dossier de travail."""
        milieu = "name: m\nsteps:\n  - id: b\n    type: workflow\n    path: ../enfant.yaml\n  - id: f\n    type: end\n    message: \"{{b}}\"\n"
        self.ecrire({"p.yaml": "name: p\nsteps:\n  - id: a\n    type: workflow\n    path: communs/milieu.yaml\n",
                     "communs/milieu.yaml": milieu, "enfant.yaml": ENFANT})
        self.assertEqual(self.lancer("p.yaml")[0].ctx["a"]["output"], "bonjour monde")

    def test_le_ctx_du_parent_reste_isole(self):
        """L'enfant ne voit pas les étapes du parent et n'écrase pas les siennes, même avec les mêmes ids."""
        enfant = "name: e\nsteps:\n  - id: x\n    type: transform\n    expression: \"'enfant'\"\n  - id: fin\n    type: end\n    message: \"[{{secret}}]\"\n"
        parent = ("name: p\nsteps:\n  - id: secret\n    type: transform\n    expression: \"'s'\"\n"
                  "  - id: x\n    type: transform\n    expression: \"'parent'\"\n"
                  "  - id: appel\n    type: workflow\n    path: e.yaml\n")
        self.ecrire({"p.yaml": parent, "e.yaml": enfant})
        ctx = self.lancer("p.yaml")[0].ctx
        self.assertEqual((ctx["x"]["output"], ctx["appel"]["output"]), ("parent", "[]"))

    def test_les_serveurs_mcp_ne_sont_fermes_qu_a_la_fin_du_parent(self):
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": ENFANT})
        with mock.patch("mcp_client.close_all") as fermer:
            self.lancer("p.yaml")
        self.assertEqual(fermer.call_count, 1)

    def test_le_bac_a_sable_s_applique_a_l_enfant(self):
        enfant = "name: e\nsteps:\n  - id: ecrire\n    type: file_write\n    path: \"%s\"\n    content: x\n" \
                 % (self.dossier / "dehors.txt").as_posix()
        self.ecrire({"p.yaml": "name: p\nsteps:\n  - id: appel\n    type: workflow\n    path: e.yaml\n", "e.yaml": enfant})
        _, _, r = self.lancer("p.yaml", sandbox_roots=[self.dossier / "output"])
        self.assertEqual(r["status"], "error")
        self.assertIn("Accès refusé", r["message"])
        self.assertFalse((self.dossier / "dehors.txt").exists())


class EvenementsTests(Base):
    """04.02 : événements de l'enfant transmis au parent."""

    MILIEU = "name: m\nsteps:\n  - id: b\n    type: workflow\n    path: enfant.yaml\n"
    GRAND_PARENT = "name: g\nsteps:\n  - id: a\n    type: workflow\n    path: milieu.yaml\n"

    def test_ids_prefixes_et_etape_appelante(self):
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": ENFANT})
        _, ev, _ = self.lancer("p.yaml")
        self.assertEqual(self.demarrees(ev), ["appel", "appel/salut", "appel/fin", "fin"])
        self.assertEqual([e.get("parent") for e in ev if e["type"] == "step_start"], [None, "appel", "appel", None])

    def test_un_seul_debut_et_une_seule_fin(self):
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": ENFANT})
        types = [e["type"] for e in self.lancer("p.yaml")[1]]
        for kind in ("workflow_start", "workflow_done", "subworkflow_start", "subworkflow_done"):
            self.assertEqual(types.count(kind), 1, kind)

    def test_deux_niveaux(self):
        self.ecrire({"g.yaml": self.GRAND_PARENT, "milieu.yaml": self.MILIEU, "enfant.yaml": ENFANT})
        _, ev, _ = self.lancer("g.yaml")
        self.assertEqual(self.demarrees(ev), ["a", "a/b", "a/b/salut", "a/b/fin"])
        self.assertEqual([e.get("parent") for e in ev if e["type"] == "step_start"], [None, "a", "a/b", "a/b"])
        self.assertEqual([e["step_id"] for e in ev if e["type"] == "subworkflow_start"], ["a", "a/b"])

    def test_validation_dans_l_enfant(self):
        """La question porte l'id de l'étape de l'enfant et la réponse du parent lui parvient."""
        enfant = ("name: e\nsteps:\n  - id: ok\n    type: human_approval\n    message: On y va ?\n"
                  "    on_approve: oui\n    on_reject: non\n"
                  "  - id: oui\n    type: end\n    message: accepté\n  - id: non\n    type: end\n    message: refusé\n")
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": enfant})
        moteur, ev, _ = self.lancer("p.yaml", approval_wait=lambda: "approved")
        self.assertEqual([e["step_id"] for e in ev if e["type"] == "human_approval_required"], ["appel/ok"])
        self.assertEqual(moteur.ctx["appel"]["output"], "accepté")

    def test_saisie_dans_l_enfant(self):
        """Le fichier de saisie par défaut porte le nom de l'étape appelante : pas de collision avec le parent."""
        enfant = "name: e\nsteps:\n  - id: q\n    type: user_input\n    prompt: Nom ?\n"
        parent = "name: p\nsteps:\n  - id: appel\n    type: workflow\n    path: e.yaml\n"
        self.ecrire({"p.yaml": parent, "e.yaml": enfant})
        avant = os.getcwd()
        os.chdir(self.dossier)
        try:
            moteur, _, _ = self.lancer("p.yaml", input_wait=lambda demande: {"text": "Ada"})
        finally:
            os.chdir(avant)
        q = moteur.ctx["appel"]["steps"]["q"]
        self.assertEqual((q["output"], q["path"]), ("Ada", "tmp/saisie/appel/q.txt"))

    def test_avertissement_situe(self):
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": ENFANT + "    mesage: x\n"})
        messages = [e["message"] for e in self.lancer("p.yaml")[1] if e["type"] == "workflow_warning"]
        self.assertEqual(len(messages), 1)
        self.assertIn("étape « appel » (enfant.yaml)", messages[0])

    def test_sans_interface(self):
        """Au terminal (aucun rappel d'événements), l'enfant s'exécute aussi."""
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": ENFANT})
        self.assertEqual(WorkflowEngine(str(self.dossier / "p.yaml")).run()["status"], "done")


class HistoriqueTests(Base):
    """04.02 : étapes de l'enfant dans l'historique du portail."""

    def enregistrer(self, **kwargs):
        from portal import Portal
        portail = Portal(self.dossier, self.dossier / "runs.jsonl", base_dir=self.dossier)
        rec = portail.recorder("p.yaml")
        self.lancer("p.yaml", event_callback=rec.on_event, **kwargs)
        return rec.finish()

    def test_etapes_rangees_sous_l_etape_appelante(self):
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": ENFANT})
        r = self.enregistrer()
        self.assertEqual(([s["id"] for s in r["steps"]], r["status"], r["path"]), (["appel", "fin"], "ok", ["appel", "fin"]))
        self.assertEqual([(s["id"], s["status"], s["output"]) for s in r["steps"][0]["children"]],
                         [("appel/salut", "ok", "ok"), ("appel/fin", "ok", "bonjour Alice")])

    def test_echec_tolere_dans_l_enfant(self):
        """Avec continue_on_error, l'erreur de l'enfant ne met pas tout le lancement en échec."""
        enfant = "name: e\nsteps:\n  - id: casse\n    type: python\n    code: raise SystemExit(2)\n  - id: b\n    type: log\n    message: x\n"
        self.ecrire({"p.yaml": PARENT.replace("path: enfant.yaml", "path: enfant.yaml\n    continue_on_error: true"),
                     "enfant.yaml": enfant})
        r = self.enregistrer()
        self.assertEqual((r["status"], r["error"], r["steps"][0]["status"]), ("ok", "", "error"))
        self.assertEqual([s["status"] for s in r["steps"][0]["children"]], ["error", "notrun"])

    def test_nouveau_passage_remplace_le_precedent(self):
        parent = ("name: p\nsteps:\n  - id: appel\n    type: workflow\n    path: enfant.yaml\n    max_visits: 2\n"
                  "    on_max_visits: fin\n    next: appel\n  - id: fin\n    type: end\n")
        self.ecrire({"p.yaml": parent, "enfant.yaml": ENFANT})
        r = self.enregistrer()
        self.assertEqual(r["path"], ["appel", "appel", "fin"])
        self.assertEqual(len(r["steps"][0]["children"]), 2)

    def test_fichiers_ecrits_par_l_enfant(self):
        cible = (self.dossier / "sortie.txt").as_posix()
        self.ecrire({"p.yaml": "name: p\nsteps:\n  - id: appel\n    type: workflow\n    path: e.yaml\n",
                     "e.yaml": f"name: e\nsteps:\n  - id: w\n    type: file_write\n    path: \"{cible}\"\n    content: abc\n"})
        self.assertEqual(self.enregistrer()["files"], [{"path": cible, "size": 3}])


class ServeurMcpTests(Base):
    """04.02 : suivi par le serveur MCP (csflow_status)."""

    def test_progression_et_resultat_du_workflow_principal(self):
        mcp_server = charger_mcp_server()
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": ENFANT})
        run = mcp_server.Run("p.yaml")
        self.lancer("p.yaml", event_callback=run.on_event)
        run.finish()
        s = run.snapshot()
        self.assertEqual((s["status"], s["progress"]), ("done", "2/2"))
        self.assertEqual(s["result"], {"step": "appel", "output": "bonjour Alice"})
        self.assertIn("appel/salut", [e["id"] for e in s["steps"]])


class ErreursTests(Base):
    """04.03 : erreur dans l'enfant."""

    CASSE = "name: e\nsteps:\n  - id: avant\n    type: transform\n    expression: \"'lu'\"\n" \
            "  - id: casse\n    type: python\n    code: \"import sys; print('disque plein'); sys.exit(2)\"\n"

    def test_le_parent_s_arrete_avec_le_message_de_l_enfant(self):
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": self.CASSE})
        _, ev, r = self.lancer("p.yaml")
        self.assertEqual((r["status"], r["message"], r["step_id"]), ("error", "disque plein", "appel"))
        self.assertNotIn("fin", self.demarrees(ev))

    def test_continue_on_error_garde_les_etapes_faites(self):
        parent = PARENT.replace("path: enfant.yaml", "path: enfant.yaml\n    continue_on_error: true") \
                       .replace("appel.steps.salut", "appel.steps.avant")
        self.ecrire({"p.yaml": parent, "enfant.yaml": self.CASSE})
        moteur, ev, r = self.lancer("p.yaml")
        self.assertEqual((r["status"], r["message"]), ("done", "disque plein / lu"))
        self.assertEqual(moteur.ctx["appel"]["status"], "error")
        self.assertNotIn("workflow_error", [e["type"] for e in ev])

    def test_routage_sur_le_statut(self):
        parent = """
name: p
steps:
  - id: appel
    type: workflow
    path: enfant.yaml
    continue_on_error: true
    next_if:
      - when: {"==": [{"var": "appel.status"}, "error"]}
        goto: secours
  - id: fin
    type: end
    message: normal
  - id: secours
    type: end
    message: secours
"""
        self.ecrire({"p.yaml": parent, "enfant.yaml": self.CASSE})
        self.assertEqual(self.lancer("p.yaml")[2]["message"], "secours")

    def test_enfant_refuse_par_le_controle(self):
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": "name: e\nsteps:\n  - id: a\n    type: inconnu\n"})
        r = self.lancer("p.yaml")[2]
        self.assertEqual(r["status"], "error")
        self.assertTrue(r["message"].startswith("enfant.yaml : Workflow non exécuté : ligne 4"), r["message"])


class GardeFousTests(Base):
    """04.04 : appels circulaires, profondeur, fichier absent ou illisible."""

    @staticmethod
    def appelant(cible):
        return f"name: x\nsteps:\n  - id: s\n    type: workflow\n    path: {cible}\n"

    def test_appel_circulaire_indirect(self):
        self.ecrire({"a.yaml": self.appelant("b.yaml"), "b.yaml": self.appelant("./a.yaml")})
        _, ev, r = self.lancer("a.yaml")
        self.assertEqual((r["status"], r["message"]), ("error", "appel circulaire : a.yaml → b.yaml → a.yaml"))
        self.assertEqual(self.demarrees(ev), ["s", "s/s"])

    def test_deux_appels_du_meme_enfant_ne_sont_pas_circulaires(self):
        self.ecrire({"p.yaml": self.appelant("enfant.yaml") + "  - id: t\n    type: workflow\n    path: enfant.yaml\n",
                     "enfant.yaml": ENFANT})
        self.assertEqual(self.lancer("p.yaml")[2]["status"], "done")

    def test_trois_niveaux_acceptes_quatre_refuses(self):
        self.ecrire({f"n{i}.yaml": self.appelant(f"n{i + 1}.yaml") for i in range(4)})
        self.ecrire({"n4.yaml": ENFANT})
        self.assertEqual(self.lancer("n1.yaml")[2]["status"], "done")
        r = self.lancer("n0.yaml")[2]
        self.assertEqual(r["status"], "error")
        self.assertIn("profondeur maximale atteinte (3 niveaux", r["message"])

    def test_fichier_absent_ou_illisible(self):
        self.ecrire({"liste.yaml": "- a\n- b\n", "casse.yaml": "name: [\n"})
        (self.dossier / "dossier").mkdir()
        for cible, attendu in (("absent.yaml", "introuvable"), ("dossier", "introuvable"),
                               ("liste.yaml", "illisible"), ("casse.yaml", "illisible")):
            self.ecrire({"p.yaml": self.appelant(cible)})
            r = self.lancer("p.yaml")[2]
            self.assertEqual(r["status"], "error", cible)
            self.assertIn(f"sous-workflow {attendu} : {cible}", r["message"])

    def test_un_brouillon_reste_sous_bac_a_sable(self):
        """Appelé par un workflow sans restriction, un brouillon n'écrit toujours que dans output/ et documents/."""
        from portal import Portal
        wdir = self.dossier / "workflows"
        dehors = (self.dossier / "dehors.txt").as_posix()
        self.ecrire({"workflows/p.yaml": self.appelant("brouillon.yaml"),
                     "workflows/brouillon.yaml": f"name: b\nsteps:\n  - id: w\n    type: file_write\n    path: \"{dehors}\"\n    content: x\n"})
        portail = Portal(wdir, self.dossier / "runs.jsonl", base_dir=self.dossier)
        self.assertEqual(self.lancer("workflows/p.yaml", sandbox_for=portail.sandbox_roots_for)[2]["status"], "done")
        os.remove(dehors)
        portail.mark_draft("brouillon.yaml")
        r = self.lancer("workflows/p.yaml", sandbox_for=portail.sandbox_roots_for)[2]
        self.assertIn("Accès refusé", r["message"])
        self.assertFalse(Path(dehors).exists())


class ArretTests(Base):
    """04.05 : arrêt propagé à l'enfant."""

    PARENT = "name: p\nsteps:\n  - id: appel\n    type: workflow\n    path: e.yaml\n    continue_on_error: true\n  - id: fin\n    type: end\n"

    def test_arret_entre_deux_etapes_de_l_enfant(self):
        """L'arrêt l'emporte sur continue_on_error, et il n'est annoncé qu'une fois."""
        stop = threading.Event()
        enfant = "name: e\nsteps:\n  - id: a\n    type: transform\n    expression: \"1\"\n  - id: b\n    type: transform\n    expression: \"2\"\n"
        self.ecrire({"p.yaml": self.PARENT, "e.yaml": enfant})
        _, ev, r = self.lancer("p.yaml", cancel=stop,
                               event_callback=lambda e: stop.set() if e.get("step_id") == "appel/a" else None)
        self.assertEqual((r["status"], r["step_id"]), ("cancelled", "appel"))
        self.assertEqual(self.demarrees(ev), ["appel", "appel/a"])
        self.assertEqual([e["type"] for e in ev if e["type"].endswith("workflow_cancelled")],
                         ["subworkflow_cancelled", "workflow_cancelled"])

    def test_arret_d_un_script_de_l_enfant(self):
        """Un script en cours dans l'enfant est interrompu sans attendre sa fin ; l'historique le montre arrêté."""
        import time
        from portal import Portal
        self.ecrire({"p.yaml": self.PARENT,
                     "e.yaml": "name: e\nsteps:\n  - id: long\n    type: python\n    code: \"import time; time.sleep(30)\"\n"})
        rec = Portal(self.dossier, self.dossier / "runs.jsonl", base_dir=self.dossier).recorder("p.yaml")
        stop = threading.Event()

        def suivre(ev):
            rec.on_event(ev)
            if ev["type"] == "step_start" and ev["step_id"] == "appel/long":
                threading.Timer(0.3, stop.set).start()
        debut = time.time()
        r = self.lancer("p.yaml", cancel=stop, event_callback=suivre)[2]
        self.assertLess(time.time() - debut, 10)
        self.assertEqual(r["status"], "cancelled")
        enregistre = rec.finish()
        self.assertEqual((enregistre["status"], enregistre["steps"][0]["status"]), ("cancelled", "cancelled"))
        self.assertEqual(enregistre["steps"][0]["children"][0]["status"], "cancelled")


class ControleTests(Base):
    """04.06 : contrôle par schema.check (texte seul) et schema.check_file (sous-workflows ouverts)."""

    def controler(self, nom="p.yaml"):
        import schema
        return [(niveau, msg) for niveau, _, msg in schema.check_file(self.dossier / nom)]

    def erreurs_texte(self, etape):
        import schema
        return [m for n, _, m in schema.check("name: s\nsteps:\n  - id: a\n    type: workflow\n" + etape) if n == "error"]

    def test_texte_seul(self):
        self.assertEqual(self.erreurs_texte("    path: x.yaml\n    inputs: {a: 1}\n"), [])
        self.assertEqual(self.erreurs_texte("    path: x.yaml\n    inputs:\n"), [])
        self.assertIn("path", self.erreurs_texte("")[0])
        self.assertIn("nom de fichier", self.erreurs_texte("    path: [x.yaml]\n")[0])
        self.assertIn("inputs", self.erreurs_texte("    path: x.yaml\n    inputs: texte\n")[0])
        self.assertIn("{{variable}}", self.erreurs_texte("    path: \"{{today}}.yaml\"\n")[0])

    def test_fichiers_valides(self):
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": ENFANT})
        self.assertEqual(self.controler(), [])

    def test_absent_circulaire_profondeur_et_ligne(self):
        import schema
        appelant = GardeFousTests.appelant
        self.ecrire({"p.yaml": appelant("absent.yaml")})
        self.assertEqual([(n, ligne) for n, ligne, _ in schema.check_file(self.dossier / "p.yaml")], [("error", 5)])
        self.ecrire({"p.yaml": appelant("b.yaml"), "b.yaml": appelant("p.yaml")})
        self.assertIn("appel circulaire : p.yaml → b.yaml → p.yaml", self.controler()[0][1])
        self.ecrire({f"n{i}.yaml": appelant(f"n{i + 1}.yaml") for i in range(4)})
        self.ecrire({"n4.yaml": ENFANT})
        self.assertEqual(self.controler("n1.yaml"), [])
        self.assertIn("profondeur", self.controler("n0.yaml")[0][1])

    def test_erreur_dans_l_enfant(self):
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": "name: e\nsteps:\n  - id: a\n    type: inconnu\n"})
        self.assertIn("erreur dans le sous-workflow enfant.yaml, ligne 4", self.controler()[0][1])

    def test_entree_inconnue(self):
        self.ecrire({"p.yaml": PARENT.replace("nom: ", "nmo: "), "enfant.yaml": ENFANT})
        (niveau, message), = self.controler()
        self.assertEqual(niveau, "warn")
        self.assertIn("« nmo » n'est pas déclarée dans enfant.yaml", message)
        self.assertIn("« nom »", message)

    def test_agent_de_l_enfant_dans_une_boucle_sans_limite(self):
        boucle = "name: p\nsteps:\n  - id: a\n    type: workflow\n    path: e.yaml\n    next: a\n"
        self.ecrire({"p.yaml": boucle, "e.yaml": "name: e\nsteps:\n  - id: x\n    type: agent\n    prompt: y\n"})
        self.assertIn("max_visits", self.controler()[0][1])
        self.ecrire({"p.yaml": boucle + "    max_visits: 3\n"})
        self.assertEqual(self.controler(), [])

    def test_carte_du_portail(self):
        """Étiquettes et prérequis tiennent compte des sous-workflows ; un fichier absent bloque le lancement."""
        from portal import Portal
        portail = Portal(self.dossier, self.dossier / "runs.jsonl", base_dir=self.dossier)
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": ENFANT.replace("transform\n    expression: \"'ok'\"", "agent\n    prompt: x")})
        carte = portail.card("p.yaml")
        self.assertEqual((carte["ready"], carte["tags"]["agent"], len(carte["steps"])), (True, True, 2))
        os.remove(self.dossier / "enfant.yaml")
        carte = portail.card("p.yaml")
        self.assertFalse(carte["ready"])
        self.assertIn("sous-workflow introuvable : enfant.yaml", carte["missing"][0])
        # … mais pas l'enregistrement : on peut écrire le parent avant l'enfant
        self.assertTrue(portail.save_yaml("p.yaml", PARENT)["ok"])

    def test_etape_humaine_de_l_enfant_refusee_par_mcp(self):
        """Une saisie dans un sous-workflow lirait l'entrée standard du serveur MCP : le lancement est refusé."""
        mcp_server = charger_mcp_server()
        self.ecrire({"p.yaml": PARENT, "enfant.yaml": "name: e\nsteps:\n  - id: q\n    type: user_input\n    prompt: Nom ?\n"})
        mcp_server.WORKFLOWS = self.dossier
        with self.assertRaisesRegex(mcp_server.ToolError, "human step"):
            mcp_server.tool_run({"workflow": "p.yaml"})
        self.assertTrue(mcp_server.tool_check({"workflow": "p.yaml"})["needs_human"])


class MeteoTests(unittest.TestCase):
    """weather-2.yaml, qui interroge les villes en même temps (étape parallel), produit les mêmes fichiers que weather.yaml."""

    def fichiers(self, workflow):
        import io
        from nodes import REGISTRY

        class Reponse(io.BytesIO):
            status = 200

        def urlopen(req, timeout):
            return Reponse(('{"adresse": "%s", "latitude": 1, "longitude": 2, "current_weather": {"temperature": 7.5, '
                            '"windspeed": 3, "winddirection": 90, "weathercode": 1, "is_day": 1, '
                            '"time": "2026-12-22T12:00"}}' % req.full_url).encode())

        python = REGISTRY["python"]              # tout sauf l'ouverture du navigateur

        def sans_navigateur(params):
            return {"output": "", "status": "ok"} if "webbrowser" in str(params.get("code")) else python(params)

        avant = os.getcwd()
        with tempfile.TemporaryDirectory() as dossier:
            os.chdir(dossier)
            try:
                with mock.patch("nodes.http_node.urlopen", urlopen), mock.patch.dict(REGISTRY, {"python": sans_navigateur}):
                    r = WorkflowEngine(str(ROOT / "workflows" / workflow)).run()
                contenu = {p.name: p.read_text(encoding="utf-8") for p in Path("tmp").iterdir()}
            finally:
                os.chdir(avant)
        self.assertEqual(r["status"], "done", r["message"])
        return contenu

    def test_memes_fichiers(self):
        attendu, obtenu = self.fichiers("weather.yaml"), self.fichiers("weather-2.yaml")
        self.assertEqual(len(attendu), 12)       # 10 villes, le script et la page
        self.assertEqual(obtenu, attendu)


if __name__ == "__main__":
    unittest.main()
