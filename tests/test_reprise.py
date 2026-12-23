"""sauvegarde.py, `checkpoint_dir` et `resume_from` : état d'un lancement écrit au fil de l'eau, puis reprise."""

import contextlib
import hashlib
import io
import json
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


if __name__ == "__main__":
    unittest.main()
