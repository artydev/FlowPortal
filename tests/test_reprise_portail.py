"""Reprise d'un lancement depuis le portail : app.portal_resume, historique, lancements interrompus."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
for _dossier in (ROOT, ROOT / "tests"):
    if str(_dossier) not in sys.path:
        sys.path.insert(0, str(_dossier))

import portal  # noqa: E402
import sauvegarde  # noqa: E402
from test_app_portal import FakeEel  # noqa: E402

VALIDATION = """name: validation
inputs:
  sujet: Rapport
steps:
  - id: ecrire
    type: file_write
    path: output/a.txt
    content: "{{sujet}}"
  - id: valider
    type: human_approval
    message: OK ?
    on_approve: oui
    on_reject: non
  - id: oui
    type: end
    message: "accepté : {{sujet}}"
  - id: non
    type: end
    message: refusé
"""

ECHEC = """name: echec
steps:
  - id: a
    type: log
    message: A
  - id: b
    type: file_read
    path: absent.txt
  - id: fin
    type: end
"""


class ReprisePortailTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.fake = FakeEel()
        cls._patch = mock.patch.dict(sys.modules, {"eel": cls.fake})
        cls._patch.start()
        sys.modules.pop("app", None)
        cls._cwd = os.getcwd()
        import app
        cls.app = app

    @classmethod
    def tearDownClass(cls):
        cls._patch.stop()
        sys.modules.pop("app", None)
        os.chdir(cls._cwd)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "workflows").mkdir()
        self.ecrire("v.yaml", VALIDATION)
        self.ecrire("e.yaml", ECHEC)
        self.fake.events.clear()
        self.portal = self.ouvrir()
        for nom, valeur in (("APP_DIR", self.root), ("WORKFLOWS_DIR", self.root / "workflows")):
            self.remplacer(nom, valeur)
        os.chdir(self.root)
        self.addCleanup(os.chdir, self._cwd)
        sortie = contextlib.redirect_stdout(io.StringIO())
        sortie.__enter__()
        self.addCleanup(sortie.__exit__, None, None, None)

    def remplacer(self, nom, valeur):
        p = mock.patch.object(self.app, nom, valeur)
        p.start()
        self.addCleanup(p.stop)

    def ouvrir(self):
        """Ouvre (ou rouvre) le portail sur le dossier de test."""
        p = portal.Portal(self.root / "workflows", self.root / "runs.jsonl", base_dir=self.root)
        self.remplacer("PORTAL", p)
        return p

    def ecrire(self, nom, texte):
        (self.root / "workflows" / nom).write_text(texte, encoding="utf-8")

    def attendre(self, condition, delai=10):
        fin = time.time() + delai
        while not condition():
            self.assertLess(time.time(), fin, "délai dépassé")
            time.sleep(0.01)

    def recus(self, kind):
        return [a[0] for n, a in self.fake.events if n == "receiveEvent" and a[0].get("type") == kind]

    def attendre_validation(self, nombre=1):
        self.attendre(lambda: len(self.recus("human_approval_required")) >= nombre and self.app._approval_event)

    def attendre_fin(self, nombre=1):
        """Dernier enregistrement, après `nombre` lancements terminés."""
        self.attendre(lambda: len(self.recus("portal_run_saved")) >= nombre)
        return self.app.portal_runs(None, 1)[0]

    def arreter_a_la_validation(self):
        self.assertTrue(self.app.portal_run("v.yaml", {"sujet": "Bilan"})["ok"])
        self.attendre_validation()
        self.app.portal_stop()
        return self.attendre_fin()

    def test_arret_fermeture_puis_reprise_a_la_validation(self):
        avant = self.arreter_a_la_validation()
        self.assertEqual((avant["status"], avant["resumable"]), ("cancelled", True))
        self.ouvrir()
        (self.root / "output" / "a.txt").unlink()
        self.assertEqual(self.app.portal_resume(avant["id"]), {"ok": True})
        self.attendre_validation(2)
        self.app.resolve_approval("approved")
        apres = self.app.portal_run_detail(self.attendre_fin(2)["id"])["run"]
        self.assertEqual((apres["status"], apres["resumed"], apres["resumable"]), ("ok", True, False))
        self.assertEqual({s["id"]: s["status"] for s in apres["steps"]},
                         {"ecrire": "ok", "valider": "ok", "oui": "ok", "non": "notrun"})
        self.assertEqual(apres["steps"][2]["output"], "accepté : Bilan")
        self.assertEqual(apres["path"], ["ecrire", "valider", "oui"])
        self.assertEqual(apres["inputs"], {"sujet": "Bilan"})
        self.assertFalse((self.root / "output" / "a.txt").exists())            # l'étape faite n'est pas refaite

    def test_une_fois_repris_seul_le_dernier_se_reprend(self):
        avant = self.arreter_a_la_validation()
        self.app.portal_resume(avant["id"])
        self.attendre_validation(2)
        self.app.portal_stop()
        self.attendre_fin(2)
        self.assertEqual([r["resumable"] for r in self.app.portal_runs(None, 5)], [True, False])

    def test_lancement_reussi_sauvegarde_effacee(self):
        self.app.portal_run("v.yaml", {})
        self.attendre_validation()
        self.app.resolve_approval("rejected")
        self.assertFalse(self.attendre_fin()["resumable"])
        self.assertEqual(sauvegarde.lister(self.portal.sauvegardes), [])

    def test_yaml_modifie(self):
        avant = self.arreter_a_la_validation()
        self.ecrire("v.yaml", VALIDATION.replace("refusé", "non"))
        res = self.app.portal_resume(avant["id"])
        self.assertFalse(res["ok"] or res["forcable"])
        self.assertIn("modifié", res["error"])
        self.assertEqual(len(self.app.portal_runs(None, 5)), 1)                # un refus n'ajoute rien à l'historique

    def test_echec_corrige_puis_repris(self):
        self.app.portal_run("e.yaml", {})
        avant = self.attendre_fin()
        self.assertEqual((avant["status"], avant["resumable"]), ("error", True))
        (self.root / "absent.txt").write_text("là", encoding="utf-8")
        self.assertTrue(self.app.portal_resume(avant["id"])["ok"])
        apres = self.app.portal_run_detail(self.attendre_fin(2)["id"])["run"]
        self.assertEqual(apres["status"], "ok")
        self.assertEqual(apres["path"], ["a", "b", "fin"])
        self.assertNotIn("reason", apres["steps"][1])

    def test_etape_a_effet_de_bord(self):
        self.ecrire("e.yaml", ECHEC.replace("type: file_read\n    path: absent.txt", "type: shell\n    cmd: exit 3"))
        self.app.portal_run("e.yaml", {})
        avant = self.attendre_fin()
        res = self.app.portal_resume(avant["id"])
        self.assertTrue(res["forcable"], res)
        self.assertTrue(self.app.portal_resume(avant["id"], True)["ok"])
        self.assertEqual(self.attendre_fin(2)["status"], "error")              # la commande a bien été relancée

    def test_refus_pendant_un_lancement_ou_sans_lancement(self):
        self.assertIn("introuvable", self.app.portal_resume("inconnu")["error"])
        self.app._run_busy.set()
        try:
            self.assertIn("déjà en cours", self.app.portal_resume("inconnu")["error"])
        finally:
            self.app._run_busy.clear()

    def test_ancien_lancement_sans_run_id(self):
        """historique écrit avant cette version"""
        self.portal.history.append({"id": "vieux", "file": "v.yaml", "status": "cancelled", "steps": [], "files": []})
        self.assertFalse(self.app.portal_runs(None, 1)[0]["resumable"])
        self.assertIn("aucune sauvegarde", self.app.portal_resume("vieux")["error"])

    def test_personne_ne_repond(self):
        """passé le délai, la validation n'est pas un refus : le lancement attend d'être repris"""
        with mock.patch.object(self.app, "DUREE_MAX", 0.3):
            self.app.portal_run("v.yaml", {})
            avant = self.attendre_fin()
        self.assertEqual((avant["status"], avant["resumable"]), ("cancelled", True))
        self.assertIn("Personne n'a répondu", avant["error"])
        self.app.portal_resume(avant["id"])
        self.attendre_validation(2)
        self.app.resolve_approval("approved")
        self.assertEqual(self.attendre_fin(2)["status"], "ok")

    def tuer_pendant_la_validation(self):
        """Exécute v.yaml dans un autre programme, tué pendant que la validation attend."""
        code = ("import os, sys; sys.path.insert(0, sys.argv[1]); import engine\n"
                "engine.WorkflowEngine('workflows/v.yaml', event_callback=lambda ev: None, checkpoint_dir='sauvegardes',\n"
                "                      approval_wait=lambda: os._exit(9), inputs={'sujet': 'Bilan'}).run()\n")
        subprocess.run([sys.executable, "-c", code, str(ROOT)], stdout=subprocess.DEVNULL, timeout=60)

    def test_portail_tue_puis_rouvert(self):
        self.tuer_pendant_la_validation()
        p = self.ouvrir()
        self.assertEqual(p.retrouver_interrompus(), 1)
        self.assertEqual(p.retrouver_interrompus(), 0)
        rec = self.app.portal_run_detail(self.app.portal_runs(None, 1)[0]["id"])["run"]
        self.assertEqual((rec["status"], rec["resumable"], rec["path"]), ("interrupted", True, ["ecrire", "valider"]))
        self.assertEqual(rec["inputs"], {"sujet": "Bilan"})
        self.assertEqual([s["status"] for s in rec["steps"]], ["ok", "cancelled", "notrun", "notrun"])
        self.assertTrue(self.app.portal_resume(rec["id"])["ok"])
        self.attendre_validation()
        self.app.resolve_approval("approved")
        apres = self.app.portal_run_detail(self.attendre_fin()["id"])["run"]
        self.assertEqual((apres["status"], apres["path"]), ("ok", ["ecrire", "valider", "oui"]))
        self.assertEqual(apres["files"], [{"path": "output/a.txt", "size": 5}])

    def test_interrompu_ignore_ce_qui_tourne_ailleurs(self):
        self.tuer_pendant_la_validation()
        verrou = sauvegarde.Verrou(self.portal.sauvegardes, sauvegarde.lister(self.portal.sauvegardes)[0])
        self.assertEqual(self.portal.retrouver_interrompus(), 0)
        verrou.liberer()
        self.assertEqual(self.portal.retrouver_interrompus(), 1)

    def test_interrompu_sauvegarde_inexploitable(self):
        """workflow supprimé ou sauvegarde abîmée : le portail s'ouvre quand même"""
        self.tuer_pendant_la_validation()
        run_id = sauvegarde.lister(self.portal.sauvegardes)[0]
        etat = sauvegarde.lire(self.portal.sauvegardes, run_id)
        for abime in ({**etat, "fichier": "parti.yaml"}, {**etat, "ctx": None}, {**etat, "debut": "x"}, {"current_id": "a"}):
            sauvegarde.ecrire(self.portal.sauvegardes, run_id, abime)
            self.assertEqual(self.portal.retrouver_interrompus(), 0)
        (self.portal.sauvegardes / run_id / "state.json").write_text("{", encoding="utf-8")
        self.assertEqual(self.portal.retrouver_interrompus(), 0)

    def test_historique_sans_secret(self):
        self.ecrire("v.yaml", VALIDATION.replace("sujet: Rapport", "sujet: Rapport\n  api_key: ''"))
        self.app.portal_run("v.yaml", {"api_key": "tres-secret-1"})
        self.attendre_validation()
        self.app.portal_stop()
        rec = self.attendre_fin()
        self.assertNotIn("tres-secret-1", json.dumps(rec))
        self.assertIn("« api_key »", self.app.portal_resume(rec["id"])["error"])


if __name__ == "__main__":
    unittest.main()
