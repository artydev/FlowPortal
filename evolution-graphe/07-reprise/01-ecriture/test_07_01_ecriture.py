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


class Ecriture(Base):

    def test_fichier_ecrit(self):
        """state.json existe à la fin du lancement"""
        d = self.dossier / "sauvegardes"
        m, ev, _ = lancer(YAML, checkpoint_dir=d)
        e = etat(d, m)
        for cle in ("current_id", "ctx", "step_num", "visits", "yaml_sha256", "en_cours"):
            self.assertIn(cle, e)

    def test_empreinte_du_yaml(self):
        """yaml_sha256 est l'empreinte SHA-256 du fichier"""
        d = self.dossier / "sauvegardes"
        m, ev, _ = lancer(YAML, checkpoint_dir=d)
        self.assertEqual(etat(d, m)["yaml_sha256"], hashlib.sha256(YAML.encode("utf-8")).hexdigest())

    def test_rien_sans_parametre(self):
        """sans checkpoint_dir, aucun fichier n'est écrit"""
        m, ev, _ = lancer(YAML, dossier=self.dossier)
        self.assertFalse(list(self.dossier.rglob("state.json")))


if __name__ == "__main__":
    unittest.main()
