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


class Secrets(Base):

    def test_secret_absent(self):
        """la valeur d'une variable secrète n'est pas écrite"""
        os.environ["FP_TEST_API_KEY"] = "s3cr3t-xyz-123"
        try:
            d = self.dossier / "sauvegardes"
            m, ev, _ = lancer("""
name: secret
steps:
  - id: a
    type: log
    message: "cle={{env.FP_TEST_API_KEY}}"
  - id: fin
    type: end
""", checkpoint_dir=d)
            fichiers = list(d.rglob("state.json"))
            self.assertTrue(fichiers, "À FAIRE : aucun state.json écrit")
            self.assertNotIn("s3cr3t-xyz-123", fichiers[0].read_text(encoding="utf-8"))
        finally:
            del os.environ["FP_TEST_API_KEY"]


if __name__ == "__main__":
    unittest.main()
