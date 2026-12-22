import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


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


class Evenements(Base):

    def test_ids_prefixes(self):
        """les étapes de l'enfant apparaissent comme appel/salut"""
        m, ev, _ = lancer(PARENT, fichiers={"enfant.yaml": ENFANT})
        self.assertIn("appel/salut", etapes_demarrees(ev))

    def test_un_seul_workflow_done(self):
        """un seul workflow_done : celui du parent"""
        m, ev, _ = lancer(PARENT, fichiers={"enfant.yaml": ENFANT})
        self.assertEqual(types_evenements(ev).count("workflow_done"), 1)
        self.assertIn("appel/salut", etapes_demarrees(ev))


if __name__ == "__main__":
    unittest.main()
