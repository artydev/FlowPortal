import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class Lecture(Base):

    YAML = """
name: l
state:
  notes: {type: list, reduce: append}
  fini: {type: boolean, reduce: replace}
steps:
  - id: a
    type: transform
    expression: "'n1'"
    set: {notes: "{{a.output}}", fini: true}
    next_if:
      - when: {"var": "state.fini"}
        goto: fin
      - goto: jamais
  - id: jamais
    type: log
    message: "ne doit pas s'exécuter"
  - id: fin
    type: end
    message: "{{state.notes}}"
"""

    def test_routage_sur_l_etat(self):
        """next_if lit state.fini"""
        m, ev, _ = lancer(self.YAML)
        self.assertNotIn("jamais", etapes_demarrees(ev))

    def test_gabarit_liste(self):
        """{{state.notes}} est rendu en JSON"""
        m, ev, _ = lancer(self.YAML)
        self.assertEqual(json.loads(m.ctx.get("fin", {}).get("output") or "null"), ["n1"])



if __name__ == "__main__":
    unittest.main()
