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


if __name__ == "__main__":
    unittest.main()
