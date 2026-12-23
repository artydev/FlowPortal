"""sauvegarde.py, `checkpoint_dir` et `resume_from` : état d'un lancement écrit au fil de l'eau, puis reprise."""

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import engine  # noqa: E402
import masquage  # noqa: E402
import sauvegarde  # noqa: E402

SIMPLE = """
name: reprise
steps:
  - id: a
    type: transform
    expression: "'A'"
  - id: b
    type: transform
    expression: "'B'"
  - id: fin
    type: end
    message: "{{a.output}}{{b.output}}"
"""

VALIDATION = """
name: validation
steps:
  - id: a
    type: log
    message: x
  - id: v
    type: human_approval
    on_approve: oui
    on_reject: non
  - id: oui
    type: end
    message: accepté
  - id: non
    type: end
    message: refusé
"""


class Base(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dossier = Path(tmp.name)
        self.sauvegardes = self.dossier / "sauvegardes"

    def lancer(self, yaml_text, nom="wf.yaml", rappel=None, **options):
        """(moteur, événements, résultat) ; `rappel(ev)` est appelé à chaque événement."""
        fichier = self.dossier / nom
        fichier.write_text(yaml_text, encoding="utf-8")
        evenements = []

        def collecter(ev):
            evenements.append(ev)
            if rappel:
                rappel(ev)
        options.setdefault("checkpoint_dir", self.sauvegardes)
        with contextlib.redirect_stdout(io.StringIO()):
            moteur = engine.WorkflowEngine(str(fichier), event_callback=collecter, **options)
            resultat = moteur.run()
        return moteur, evenements, resultat

    def etat(self, moteur):
        return sauvegarde.lire(self.sauvegardes, moteur.run_id)

    def refus(self, run_id, yaml_text=SIMPLE, **options):
        _, ev, r = self.lancer(yaml_text, resume_from=run_id, **options)
        self.assertEqual(self.demarrees(ev), [])
        self.assertEqual(r["status"], "error")
        self.assertEqual(r["message"], self.messages(ev, "workflow_error"))
        return r["message"]

    @staticmethod
    def demarrees(evenements):
        return [e["step_id"] for e in evenements if e["type"] == "step_start"]

    @staticmethod
    def messages(evenements, kind):
        return " ".join(str(e.get("message", "")) for e in evenements if e["type"] == kind)


class EcritureTests(Base):
    """07.01 : contenu et écriture de state.json."""

    def test_contenu_a_la_fin(self):
        m, _, r = self.lancer(SIMPLE)
        e = self.etat(m)
        self.assertEqual(r["status"], "done")
        self.assertIsNone(e["current_id"])
        self.assertIsNone(e["en_cours"])
        self.assertEqual((e["step_num"], e["visits"]), (3, {"a": 1, "b": 1, "fin": 1}))
        self.assertEqual(e["ctx"]["fin"]["output"], "AB")
        self.assertEqual(e["fichier"], "wf.yaml")
        self.assertEqual(e["yaml_sha256"], hashlib.sha256(SIMPLE.encode("utf-8")).hexdigest())

    def test_rien_sans_dossier(self):
        self.lancer(SIMPLE, checkpoint_dir=None)
        self.assertEqual([p.name for p in self.dossier.iterdir()], ["wf.yaml"])

    def test_run_id_unique_dans_la_meme_seconde(self):
        ids = {self.lancer(SIMPLE)[0].run_id for _ in range(5)}
        self.assertEqual(len(ids), 5)

    def test_run_id_ne_sort_pas_du_dossier(self):
        for mauvais in ("", None, "..", "../x", "a/b", "a\\b", "a.b"):
            with self.assertRaises(ValueError, msg=repr(mauvais)):
                sauvegarde.ecrire(self.sauvegardes, mauvais, {})
            self.assertIsNone(sauvegarde.lire(self.sauvegardes, mauvais))

    def test_ecriture_coupee_garde_l_etat_precedent(self):
        sauvegarde.ecrire(self.sauvegardes, "r1", {"n": 1})
        with mock.patch.object(sauvegarde.os, "replace", side_effect=OSError("coupure")):
            with self.assertRaises(OSError):
                sauvegarde.ecrire(self.sauvegardes, "r1", {"n": 2})
        self.assertEqual(sauvegarde.lire(self.sauvegardes, "r1"), {"n": 1})

    def test_caractere_impossible_en_utf8(self):
        sauvegarde.ecrire(self.sauvegardes, "r1", {"t": "é \ud800 \\ud800"})
        self.assertEqual(sauvegarde.lire(self.sauvegardes, "r1"), {"t": "é \ud800 \\ud800"})

    def test_disque_plein_n_arrete_pas_le_workflow(self):
        """l'état déjà écrit serait faux pour la suite : il est effacé, avec un seul avertissement"""
        vrai, appels = sauvegarde.ecrire, []

        def ecrire(*args):
            appels.append(1)
            if len(appels) > 1:
                raise OSError("disque plein")
            vrai(*args)
        with mock.patch.object(sauvegarde, "ecrire", ecrire):
            m, ev, r = self.lancer(SIMPLE)
        self.assertEqual(r["status"], "done")
        self.assertIsNone(self.etat(m))
        self.assertEqual(len([e for e in ev if e["type"] == "workflow_warning"]), 1)
        self.assertIn("disque plein", self.messages(ev, "workflow_warning"))


class ApresChaqueEtapeTests(Base):
    """07.02 : le point de reprise à chaque instant du lancement."""

    def suivre(self, yaml_text, **options):
        """{(type d'événement, étape): state.json à cet instant}"""
        vus = {}

        def rappel(ev):
            for f in self.sauvegardes.rglob("state.json"):
                vus.setdefault((ev["type"], ev.get("step_id")), json.loads(f.read_text(encoding="utf-8")))
        m, ev, r = self.lancer(yaml_text, rappel=rappel, **options)
        return m, vus, r

    def test_au_demarrage_puis_a_la_fin_de_l_etape(self):
        _, vus, _ = self.suivre(SIMPLE)
        debut, fin = vus["step_start", "b"], vus["step_done", "b"]
        self.assertEqual((debut["current_id"], debut["en_cours"]), ("b", "b"))
        self.assertEqual((debut["step_num"], debut["visits"]), (1, {"a": 1}))
        self.assertEqual((fin["current_id"], fin["en_cours"]), ("fin", None))
        self.assertEqual((fin["step_num"], fin["visits"]), (2, {"a": 1, "b": 1}))
        self.assertEqual(fin["ctx"]["b"]["output"], "B")

    def test_etape_en_erreur_reste_a_faire(self):
        m, _, r = self.lancer(SIMPLE.replace("\"'B'\"", '"1/0"'))
        e = self.etat(m)
        self.assertEqual(r["status"], "error")
        self.assertEqual((e["current_id"], e["en_cours"], e["visits"]), ("b", "b", {"a": 1}))
        self.assertNotIn("b", e["ctx"])

    def test_erreur_toleree_est_une_etape_faite(self):
        m, vus, r = self.suivre(SIMPLE.replace("\"'B'\"", '"1/0"\n    continue_on_error: true'))
        self.assertEqual(r["status"], "done")
        self.assertEqual(vus["step_error", "b"]["current_id"], "fin")

    def test_etape_sautee(self):
        _, vus, _ = self.suivre(SIMPLE.replace("\"'B'\"", "\"'B'\"\n    skip_if: 'true'"))
        self.assertEqual(vus["step_skip", "b"]["current_id"], "fin")

    def test_set_enregistre_avec_l_etape(self):
        yaml_text = SIMPLE.replace("steps:", "state:\n  n: {type: integer, reduce: add}\nsteps:").replace(
            "\"'A'\"", "\"'A'\"\n    set: {n: 2}")
        _, vus, _ = self.suivre(yaml_text)
        self.assertEqual(vus["step_start", "a"]["ctx"]["state"], {"n": 0})
        self.assertEqual(vus["step_done", "a"]["ctx"]["state"], {"n": 2})

    def test_arret_pendant_une_etape(self):
        """une étape qui a abouti malgré l'arrêt est faite ; une étape interrompue reste à faire"""
        for statut, attendu in (("ok", ("fin", None)), ("error", ("b", "b"))):
            stop = threading.Event()

            def b(params, statut=statut):
                stop.set()
                return {"output": "x", "status": statut}
            with mock.patch.dict(engine.REGISTRY, {"log": b}):
                m, _, r = self.lancer(SIMPLE.replace("transform\n    expression: \"'B'\"", "log\n    message: x"),
                                      cancel=stop)
            e = self.etat(m)
            self.assertEqual(r["status"], "cancelled")
            self.assertEqual((e["current_id"], e["en_cours"]), attendu)

    def test_arret_pendant_une_validation(self):
        """le portail libère l'attente en répondant « rejected » : ce refus n'est pas enregistré"""
        stop = threading.Event()

        def attente():
            stop.set()
            return "rejected"
        m, _, _ = self.lancer(VALIDATION, cancel=stop, approval_wait=attente)
        e = self.etat(m)
        self.assertEqual(e["current_id"], "v")
        self.assertNotIn("v", e["ctx"])

    def test_max_visits_atteint_n_est_pas_a_reprendre(self):
        m, _, r = self.lancer("""
name: boucle
steps:
  - id: a
    type: log
    message: x
    max_visits: 2
    next: a
""")
        self.assertEqual(r["status"], "error")
        self.assertIsNone(self.etat(m)["current_id"])

    def test_sous_workflow_sans_sauvegarde_propre(self):
        (self.dossier / "enfant.yaml").write_text(SIMPLE, encoding="utf-8")
        m, _, _ = self.lancer("name: p\nsteps:\n  - id: appel\n    type: workflow\n    path: enfant.yaml\n")
        self.assertEqual([p.name for p in self.sauvegardes.iterdir()], [m.run_id])
        self.assertEqual(self.etat(m)["ctx"]["appel"]["steps"]["b"]["output"], "B")


def arret_apres(step_id):
    """Options qui arrêtent le lancement juste après l'étape `step_id`."""
    stop = threading.Event()
    return {"cancel": stop, "rappel": lambda ev: (ev["type"], ev.get("step_id")) == ("step_done", step_id) and stop.set()}


# Lance un workflow dans un autre programme, qui s'arrête net (sans finally ni nettoyage) au démarrage de l'étape b
PLANTAGE = """
import os, sys
sys.path.insert(0, sys.argv[1])
import engine
def rappel(ev):
    if ev["type"] == "step_start" and ev["step_id"] == "b":
        os._exit(9)
engine.WorkflowEngine(sys.argv[2], event_callback=rappel, checkpoint_dir=sys.argv[3]).run()
"""


class RepriseTests(Base):
    """07.03 : repartir de l'étape suivante."""

    def test_reprise_apres_un_arret(self):
        m1, _, _ = self.lancer(SIMPLE, **arret_apres("a"))
        m2, ev, r = self.lancer(SIMPLE, resume_from=m1.run_id)
        self.assertEqual(self.demarrees(ev), ["b", "fin"])
        self.assertEqual((r["status"], r["message"]), ("done", "AB"))
        self.assertEqual(m2.run_id, m1.run_id)
        self.assertEqual((ev[0]["type"], ev[0]["resumed"], ev[0]["run_id"]), ("workflow_start", True, m1.run_id))
        self.assertEqual([e["index"] for e in ev if e["type"] == "step_start"], [2, 3])

    def test_lancement_normal_sans_resumed(self):
        _, ev, _ = self.lancer(SIMPLE)
        self.assertNotIn("resumed", ev[0])

    def test_reprise_apres_un_plantage(self):
        """programme tué pendant b : ni l'état ni le verrou ne bloquent la reprise"""
        fichier = self.dossier / "wf.yaml"
        fichier.write_text(SIMPLE, encoding="utf-8")
        p = subprocess.run([sys.executable, "-c", PLANTAGE, str(ROOT), str(fichier), str(self.sauvegardes)],
                           stdout=subprocess.DEVNULL, timeout=60)
        self.assertEqual(p.returncode, 9)
        run_id = next(self.sauvegardes.iterdir()).name
        self.assertFalse(sauvegarde.en_cours_d_execution(self.sauvegardes, run_id))
        _, ev, r = self.lancer(SIMPLE, resume_from=run_id)
        self.assertEqual(self.demarrees(ev), ["b", "fin"])
        self.assertEqual(r["message"], "AB")

    def test_deux_reprises_de_suite(self):
        m1, _, _ = self.lancer(SIMPLE, **arret_apres("a"))
        self.lancer(SIMPLE, resume_from=m1.run_id, **arret_apres("b"))
        _, ev, r = self.lancer(SIMPLE, resume_from=m1.run_id)
        self.assertEqual(self.demarrees(ev), ["fin"])
        self.assertEqual(r["message"], "AB")

    def test_entrees_et_etat_restaures(self):
        yaml_text = """
name: complet
inputs:
  nom: Monde
state:
  vus: {type: list, reduce: append}
steps:
  - id: a
    type: log
    message: x
    set: {vus: "{{a.output}}"}
  - id: b
    type: log
    message: "{{nom}} {{state.vus}}"
"""
        m1, _, _ = self.lancer(yaml_text, inputs={"nom": "Ada"}, **arret_apres("a"))
        m2, _, _ = self.lancer(yaml_text, resume_from=m1.run_id)
        self.assertEqual(m2.ctx["b"]["output"], 'Ada ["x"]')

    def test_max_visits_compte_les_passages_d_avant(self):
        """b, interrompue à son seul passage autorisé, est refaite ; la boucle reste bornée"""
        yaml_text = SIMPLE.replace("\"'B'\"", "\"'B'\"\n    max_visits: 1\n    next: b")
        yaml_text = yaml_text.replace("transform\n    expression: \"'B'\"", "log\n    message: B")
        stop = threading.Event()

        def interrompue(params):
            stop.set()
            return {"output": "", "status": "error"}
        with mock.patch.dict(engine.REGISTRY, {"log": interrompue}):
            m1, _, _ = self.lancer(yaml_text, cancel=stop)
        _, ev, r = self.lancer(yaml_text, resume_from=m1.run_id)
        self.assertEqual(self.demarrees(ev), ["b"])
        self.assertIn("max_visits (1)", r["message"])

    def test_validation_reposee(self):
        stop = threading.Event()

        def attente():
            stop.set()
            return "rejected"
        m1, _, _ = self.lancer(VALIDATION, cancel=stop, approval_wait=attente)
        _, ev, r = self.lancer(VALIDATION, resume_from=m1.run_id, approval_wait=lambda: "approved")
        self.assertEqual(self.demarrees(ev), ["v", "oui"])
        self.assertEqual(r["message"], "accepté")

    def test_sans_sauvegarde(self):
        self.assertIn("aucune sauvegarde", self.refus("inconnu"))
        self.assertIn("aucune sauvegarde", self.refus("../inconnu"))
        self.assertIn("aucune sauvegarde", self.refus("inconnu", checkpoint_dir=None))
        self.assertFalse((self.sauvegardes / "inconnu").exists())

    def test_sauvegarde_abimee(self):
        m, _, _ = self.lancer(SIMPLE, **arret_apres("a"))
        sauvegarde.ecrire(self.sauvegardes, m.run_id, {**self.etat(m), "ctx": None})
        self.assertIn("abîmée", self.refus(m.run_id))

    def test_lancement_termine(self):
        m, _, _ = self.lancer(SIMPLE)
        self.assertIn("terminé", self.refus(m.run_id))

    def test_lancement_encore_en_cours(self):
        """une deuxième fenêtre du portail ne peut pas reprendre ce que la première exécute"""
        vus = []

        def rappel(ev):
            if ev["type"] == "step_start" and ev["step_id"] == "b":
                run_id = next(self.sauvegardes.iterdir()).name
                vus.append(self.refus(run_id))
        m, _, r = self.lancer(SIMPLE, rappel=rappel)
        self.assertIn("encore en cours", vus[0])
        self.assertEqual(r["status"], "done")
        self.assertFalse(sauvegarde.en_cours_d_execution(self.sauvegardes, m.run_id))


class YamlModifieTests(Base):
    """07.04 : pas de reprise si le workflow a changé."""

    def test_refus_puis_reprise_si_le_fichier_est_remis(self):
        m, _, _ = self.lancer(SIMPLE, **arret_apres("a"))
        self.assertIn("modifié", self.refus(m.run_id, SIMPLE.replace("'B'", "'C'")))
        _, _, r = self.lancer(SIMPLE, resume_from=m.run_id)
        self.assertEqual(r["message"], "AB")

    def test_modifie_et_invalide(self):
        m, _, _ = self.lancer(SIMPLE, **arret_apres("a"))
        self.assertIn("modifié", self.refus(m.run_id, SIMPLE.replace("type: end", "type: fini")))

    def test_fins_de_ligne_ignorees(self):
        m, _, _ = self.lancer(SIMPLE, **arret_apres("a"))
        (self.dossier / "wf.yaml").write_bytes(SIMPLE.replace("\n", "\r\n").encode("utf-8"))
        with contextlib.redirect_stdout(io.StringIO()):
            r = engine.WorkflowEngine(str(self.dossier / "wf.yaml"), checkpoint_dir=self.sauvegardes,
                                      resume_from=m.run_id).run()
        self.assertEqual(r["message"], "AB")


class SecretsTests(Base):
    """07.05 : aucune valeur secrète dans state.json."""

    SECRET = 's3cr3t-"xyz"-123'               # guillemets : la valeur est écrite autrement dans le JSON
    YAML = """
name: secret
inputs:
  api_key: ""
  sujet: Rapport
steps:
  - id: a
    type: log
    message: "cle={{env.FP_TEST_API_KEY}}{{api_key}}"
  - id: b
    type: log
    message: "{{a.output}} {{env.FP_TEST_API_KEY}}"
"""

    def setUp(self):
        super().setUp()
        env = mock.patch.dict(os.environ, {"FP_TEST_API_KEY": self.SECRET})
        env.start()
        self.addCleanup(env.stop)

    def test_variable_d_environnement(self):
        m1, _, _ = self.lancer(self.YAML, **arret_apres("a"))
        e = self.etat(m1)
        self.assertEqual(e["ctx"]["a"]["output"], "cle=***")
        self.assertEqual(e["masques"], ["a"])
        self.assertEqual(m1.ctx["a"]["output"], "cle=" + self.SECRET)          # l'exécution, elle, garde la valeur
        m2, ev, _ = self.lancer(self.YAML, resume_from=m1.run_id)
        self.assertEqual(m2.ctx["b"]["output"], "cle=*** " + self.SECRET)      # {{env.…}} est relu dans l'environnement
        self.assertIn("(a)", self.messages(ev, "workflow_warning"))

    def test_avertissement_a_chaque_reprise(self):
        yaml_text = self.YAML + "  - id: c\n    type: log\n    message: x\n"
        m, _, _ = self.lancer(yaml_text, **arret_apres("a"))
        self.lancer(yaml_text, resume_from=m.run_id, **arret_apres("b"))
        _, ev, _ = self.lancer(yaml_text, resume_from=m.run_id)
        self.assertIn("(a, b)", self.messages(ev, "workflow_warning"))

    def test_pas_d_avertissement_sans_masque(self):
        m, _, _ = self.lancer(SIMPLE, **arret_apres("a"))
        _, ev, _ = self.lancer(SIMPLE, resume_from=m.run_id)
        self.assertEqual(self.messages(ev, "workflow_warning"), "")

    def test_entree_secrete_saisie(self):
        """ni écrite, ni remplacée par *** en silence : la reprise est refusée"""
        m, _, _ = self.lancer(self.YAML, inputs={"api_key": "saisie-789", "sujet": "Bilan"}, **arret_apres("a"))
        texte = (self.sauvegardes / m.run_id / "state.json").read_text(encoding="utf-8")
        self.assertNotIn("saisie-789", texte)
        self.assertIn("Bilan", texte)
        self.assertIn("« api_key »", self.refus(m.run_id, self.YAML))

    def test_entree_secrete_du_yaml(self):
        """elle a gardé la valeur du fichier : la reprise la relit là"""
        yaml_text = self.YAML.replace('api_key: ""', "api_key: valeur-du-yaml").replace("{{a.output}}", "{{api_key}}")
        m, _, _ = self.lancer(yaml_text, **arret_apres("a"))
        self.assertNotIn("valeur-du-yaml", json.dumps(self.etat(m)))
        m2, _, _ = self.lancer(yaml_text, resume_from=m.run_id)
        self.assertEqual(m2.ctx["b"]["output"], "valeur-du-yaml " + self.SECRET)

    def test_masquer_une_donnee(self):
        secrets = ["12345678", "secret-long"]
        donnee = {"a": ["x secret-long", 12345678, 3, True, None], "secret-long": 1.5}
        self.assertEqual(masquage.masquer(donnee, secrets), {"a": ["x ***", "***", 3, True, None], "***": 1.5})

    def test_secret_contenu_dans_un_autre(self):
        with mock.patch.dict(os.environ, {"A_KEY": "abcdefgh", "B_KEY": "abcdefgh-suite"}):
            self.assertEqual(masquage.mask("v=abcdefgh-suite"), "v=***")

    def test_dossier_courant_n_est_pas_un_secret(self):
        """PWD est le dossier courant sous Linux : le masquer casserait les chemins d'un lancement repris"""
        with mock.patch.dict(os.environ, {"PWD": "/home/moi/flowportal", "DB_PWD": "motdepasse"}):
            self.assertEqual(masquage.mask("/home/moi/flowportal/x motdepasse"), "/home/moi/flowportal/x ***")


class NonRejouablesTests(Base):
    """07.06 : une étape à effet de bord interrompue n'est rejouée qu'avec un accord."""

    def echouer(self, etape, **fichiers):
        """run_id d'un lancement arrêté par l'échec de l'étape b, et le texte du workflow."""
        yaml_text = SIMPLE.replace("type: transform\n    expression: \"'B'\"", etape)
        for nom, texte in fichiers.items():
            (self.dossier / f"{nom}.yaml").write_text(texte, encoding="utf-8")
        with mock.patch.dict(engine.REGISTRY, {t: lambda p: {"output": "coupé", "status": "error"}
                                               for t in ("shell", "http_get", "workflow")}):
            m, _, r = self.lancer(yaml_text)
        self.assertEqual(r["status"], "error")
        return m.run_id, yaml_text

    def test_shell(self):
        run_id, yaml_text = self.echouer("type: shell\n    cmd: echo B")
        message = self.refus(run_id, yaml_text)
        self.assertIn("« b » (shell)", message)
        self.assertIn("vérifiez son effet", message)
        _, ev, r = self.lancer(yaml_text, resume_from=run_id, resume_force=True)
        self.assertEqual(self.demarrees(ev), ["b", "fin"])
        self.assertEqual(r["status"], "done")

    def test_etape_sans_effet_rejouee_sans_accord(self):
        run_id, yaml_text = self.echouer("type: http_get\n    url: http://127.0.0.1:9/")
        _, ev, _ = self.lancer(yaml_text, resume_from=run_id)
        self.assertEqual(self.demarrees(ev), ["b"])

    def test_sous_workflow_selon_son_contenu(self):
        etape = "type: workflow\n    path: enfant.yaml"
        run_id, yaml_text = self.echouer(etape, enfant=SIMPLE)
        self.assertEqual(self.lancer(yaml_text, resume_from=run_id)[2]["status"], "done")
        run_id, yaml_text = self.echouer(etape, enfant=SIMPLE.replace("type: transform\n    expression", "type: shell\n    cmd"))
        self.assertIn("(workflow)", self.refus(run_id, yaml_text))

    def test_forcer_ne_leve_que_ce_refus(self):
        m, _, _ = self.lancer(SIMPLE, **arret_apres("a"))
        self.assertIn("modifié", self.refus(m.run_id, SIMPLE + "\n", resume_force=True))

    def test_chaque_type_est_classe(self):
        """un nouveau type d'étape doit être rangé d'un côté ou de l'autre"""
        sans_effet = {"file_read", "http_get", "human_approval", "log", "mcp_tools", "route", "transform", "user_input"}
        self.assertEqual({*sauvegarde.NON_REJOUABLES, *sans_effet, "workflow", "parallel"}, set(engine.REGISTRY))


class PurgeTests(Base):
    """07.08 : seules les sauvegardes récentes sont gardées."""

    def creer(self, nombre):
        for i in range(nombre):
            sauvegarde.ecrire(self.sauvegardes, f"r{i}", {"n": i})
            os.utime(self.sauvegardes / f"r{i}", (1000 + i, 1000 + i))

    def test_garde_les_plus_recentes(self):
        self.creer(5)
        sauvegarde.purger(self.sauvegardes, garder=2)
        self.assertEqual(sauvegarde.lister(self.sauvegardes), ["r3", "r4"])
        sauvegarde.purger(self.sauvegardes)
        self.assertEqual(sauvegarde.lister(self.sauvegardes), ["r3", "r4"])

    def test_epargne_un_lancement_en_cours(self):
        self.creer(3)
        verrou = sauvegarde.Verrou(self.sauvegardes, "r0")
        os.utime(self.sauvegardes / "r0", (1000, 1000))
        sauvegarde.purger(self.sauvegardes, garder=1)
        self.assertEqual(sauvegarde.lister(self.sauvegardes), ["r0", "r2"])
        verrou.liberer()

    def test_ne_touche_pas_au_reste(self):
        """dossier absent, ou fichiers que FlowPortal n'a pas écrits"""
        sauvegarde.purger(self.dossier / "absent")
        self.creer(1)
        (self.sauvegardes / "r0" / "notes.txt").write_text("à moi", encoding="utf-8")
        sauvegarde.purger(self.sauvegardes, garder=0)
        self.assertEqual([p.name for p in (self.sauvegardes / "r0").iterdir()], ["notes.txt"])


class FichierOccupeTests(Base):
    """Windows refuse de toucher à un fichier ouvert ailleurs (antivirus, portail qui lit) : on réessaie."""

    @staticmethod
    def occupe(vrai, refus):
        """`vrai`, précédé de `refus` échecs « Accès refusé »"""
        restants = [None] * refus

        def appel(*args, **options):
            if restants:
                restants.pop()
                raise PermissionError(13, "Accès refusé")
            return vrai(*args, **options)
        return appel

    def test_ecriture(self):
        with mock.patch.object(sauvegarde.os, "replace", self.occupe(os.replace, 3)):
            m, ev, _ = self.lancer(SIMPLE, **arret_apres("a"))
        self.assertEqual(self.messages(ev, "workflow_warning"), "")
        self.assertEqual(self.etat(m)["current_id"], "b")

    def test_lecture_et_effacement(self):
        sauvegarde.ecrire(self.sauvegardes, "r1", {"n": 1})
        with mock.patch.object(Path, "read_text", self.occupe(Path.read_text, 2)):
            self.assertEqual(sauvegarde.lire(self.sauvegardes, "r1"), {"n": 1})
        fichier = self.sauvegardes / "r1" / "state.json"
        with mock.patch.object(Path, "unlink", self.occupe(Path.unlink, 2)):
            sauvegarde.supprimer(self.sauvegardes, "r1")
        self.assertFalse(fichier.exists())

    def test_occupe_trop_longtemps(self):
        """le workflow va au bout, avec un avertissement"""
        with mock.patch.object(sauvegarde, "DELAI_ECRITURE", 0.05), \
                mock.patch.object(sauvegarde.os, "replace", self.occupe(os.replace, 10 ** 4)):
            _, ev, r = self.lancer(SIMPLE)
        self.assertEqual(r["status"], "done")
        self.assertIn("ne pourra pas être repris", self.messages(ev, "workflow_warning"))

    @unittest.skipUnless(os.name == "nt", "verrouillage de fichiers propre à Windows")
    def test_fichier_vraiment_ouvert(self):
        sauvegarde.ecrire(self.sauvegardes, "r1", {"n": 1})
        fichier = open(self.sauvegardes / "r1" / "state.json", encoding="utf-8")
        threading.Timer(0.5, fichier.close).start()
        sauvegarde.ecrire(self.sauvegardes, "r1", {"n": 2})
        self.assertEqual(sauvegarde.lire(self.sauvegardes, "r1"), {"n": 2})


if __name__ == "__main__":
    unittest.main()
