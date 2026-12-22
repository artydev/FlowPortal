"""etat.py et mots-clés `state:` / `set:` : variables d'état d'un workflow."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import engine  # noqa: E402
import etat  # noqa: E402
import schema  # noqa: E402


def lancer(yaml_text, **options):
    """(moteur, événements, résultat) d'un workflow donné en texte."""
    evenements = []
    with tempfile.TemporaryDirectory() as dossier:
        fichier = Path(dossier) / "wf.yaml"
        fichier.write_text(yaml_text, encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            moteur = engine.WorkflowEngine(str(fichier), event_callback=evenements.append, **options)
            resultat = moteur.run()
    return moteur, evenements, resultat


def erreurs(yaml_text):
    return [m for niveau, _, m in schema.check(yaml_text) if niveau == "error"]


def avertissements(yaml_text):
    return [m for niveau, _, m in schema.check(yaml_text) if niveau == "warn"]


ETAPE = "steps:\n  - id: a\n    type: log\n    message: x\n"


class DeclarationTests(unittest.TestCase):
    """05.01 : valeurs de départ."""

    def test_valeur_de_depart_de_chaque_type(self):
        m, _, r = lancer("""
name: d
state:
  l: {type: list}
  d: {type: dict}
  i: {type: integer}
  n: {type: number}
  s: {type: string}
  b: {type: boolean}
""" + ETAPE)
        self.assertEqual(r["status"], "done")
        self.assertEqual(m.ctx["state"], {"l": [], "d": {}, "i": 0, "n": 0, "s": "", "b": False})

    def test_default_converti_et_copie(self):
        declarations = {"l": {"type": "list", "default": [1]}, "n": {"type": "integer", "default": "3"}}
        etat_initial = etat.valeurs_initiales(declarations)
        etat_initial["l"].append(2)
        self.assertEqual((etat_initial["n"], declarations["l"]["default"]), (3, [1]))
        etat.valeurs_initiales({"l": {"type": "list"}})["l"].append(1)
        self.assertEqual(etat.TYPES["list"], [])

    def test_sans_bloc_state_rien_ne_change(self):
        """Une étape nommée « state » reste permise dans un workflow sans variables d'état."""
        m, _, r = lancer("name: x\nsteps:\n  - id: state\n    type: transform\n    expression: \"'v'\"\n"
                         "  - id: fin\n    type: end\n    message: '{{state.output}}'\n")
        self.assertEqual((r["status"], r["message"]), ("done", "v"))

    def test_etape_nommee_state_refusee(self):
        y = "name: x\nstate:\n  v: {type: list}\nsteps:\n  - id: state\n    type: log\n    message: x\n"
        self.assertTrue([m for m in erreurs(y) if "réservé" in m])


if __name__ == "__main__":
    unittest.main()
