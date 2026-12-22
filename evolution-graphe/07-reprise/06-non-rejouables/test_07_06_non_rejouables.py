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


YAML_SHELL = """
name: effets
steps:
  - id: a
    type: transform
    expression: "'A'"
  - id: b
    type: shell
    cmd: echo effet
  - id: fin
    type: end
"""


class NonRejouables(Base):

    def preparer(self):
        d = self.dossier / "sauvegardes"
        rid = "effets_test"
        (d / rid).mkdir(parents=True)
        (d / rid / "state.json").write_text(json.dumps({
            "current_id": "b", "en_cours": "b", "step_num": 1, "visits": {"a": 1, "b": 1},
            "ctx": {"run_id": {"output": rid}, "a": {"output": "A", "status": "ok"}},
            "yaml_sha256": hashlib.sha256(YAML_SHELL.encode("utf-8")).hexdigest()}), encoding="utf-8")
        return d, rid

    def test_refus_sans_forcage(self):
        """une étape shell interrompue n'est pas rejouée"""
        d, rid = self.preparer()
        m, ev, _ = lancer(YAML_SHELL, dossier=self.dossier, checkpoint_dir=d, resume_from=rid)
        self.assertNotIn("b", etapes_demarrees(ev))
        self.assertIn("workflow_error", types_evenements(ev))

    def test_forcage(self):
        """avec resume_force, l'étape est rejouée"""
        d, rid = self.preparer()
        m, ev, _ = lancer(YAML_SHELL, dossier=self.dossier, checkpoint_dir=d, resume_from=rid, resume_force=True)
        self.assertEqual(etapes_demarrees(ev), ["b", "fin"])


if __name__ == "__main__":
    unittest.main()
