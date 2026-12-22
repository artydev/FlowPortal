import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


import hashlib
import threading

YAML = """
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


def etat(dossier_sauvegardes, moteur):
    """Contenu de state.json du lancement de `moteur`."""
    rid = moteur.ctx["run_id"]["output"]
    f = Path(dossier_sauvegardes) / rid / "state.json"
    if not f.exists():
        raise AssertionError(f"À FAIRE : {f} absent")
    return json.loads(f.read_text(encoding="utf-8"))


def arret_apres(step_id):
    """(cancel, callback) qui arrête le workflow juste après la fin de step_id."""
    stop = threading.Event()

    def cb(ev):
        if ev.get("type") == "step_done" and ev.get("step_id") == step_id:
            stop.set()
    return stop, cb


class YamlModifie(Base):

    def test_refus(self):
        """un YAML modifié empêche la reprise"""
        d = self.dossier / "sauvegardes"
        stop, cb = arret_apres("a")
        m1, ev1, _ = lancer(YAML, dossier=self.dossier, checkpoint_dir=d, cancel=stop, event_callback=cb)
        rid = m1.ctx["run_id"]["output"]
        modifie = YAML.replace("'B'", "'C'")
        m2, ev2, _ = lancer(modifie, dossier=self.dossier, checkpoint_dir=d, resume_from=rid)
        self.assertEqual(etapes_demarrees(ev2), [])
        msgs = " ".join(str(e.get("message", "")) for e in ev2 if e.get("type") == "workflow_error")
        self.assertIn("modifié", msgs)


if __name__ == "__main__":
    unittest.main()
