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


class ApresChaqueEtape(Base):

    def test_etat_a_jour_au_demarrage_de_b(self):
        """au démarrage de b, l'état indique b comme étape courante et contient a"""
        d = self.dossier / "sauvegardes"
        vu = {}

        def cb(ev):
            if ev.get("type") == "step_start" and ev.get("step_id") == "b":
                fichiers = list(d.rglob("state.json"))
                if fichiers:
                    vu.update(json.loads(fichiers[0].read_text(encoding="utf-8")))
        lancer(YAML, checkpoint_dir=d, event_callback=cb)
        self.assertTrue(vu, "À FAIRE : aucun state.json au démarrage de b")
        self.assertEqual(vu["current_id"], "b")
        self.assertEqual(vu["ctx"]["a"]["output"], "A")


if __name__ == "__main__":
    unittest.main()
