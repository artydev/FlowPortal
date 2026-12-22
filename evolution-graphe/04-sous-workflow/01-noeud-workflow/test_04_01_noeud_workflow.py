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


class NoeudWorkflow(Base):

    def test_sortie_du_sous_workflow(self):
        """output vaut le message de end de l'enfant, avec les entrées transmises"""
        m, ev, _ = lancer(PARENT, fichiers={"enfant.yaml": ENFANT})
        self.assertEqual(m.ctx.get("appel", {}).get("output"), "bonjour Alice")

    def test_ctx_de_l_enfant(self):
        """{{appel.steps.salut.output}} lit une étape de l'enfant"""
        m, ev, _ = lancer(PARENT, fichiers={"enfant.yaml": ENFANT})
        self.assertEqual(m.ctx.get("fin", {}).get("output"), "bonjour Alice / ok")


if __name__ == "__main__":
    unittest.main()
