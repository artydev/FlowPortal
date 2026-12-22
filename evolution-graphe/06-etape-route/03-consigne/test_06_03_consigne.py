import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


def workflow(agent):
    return f"""
name: aiguillage
steps:
  - id: aiguillage
    type: route
    question: "Quel traitement pour cette demande ?"
    {agent.etape()}
    choices:
      code: "question sur du code source ou une erreur"
      doc: "question sur la documentation ou une procédure"
      humain: "demande ambiguë ou sensible"
    default: humain
  - id: code
    type: log
    message: "code"
    next: fin
  - id: doc
    type: log
    message: "doc"
    next: fin
  - id: humain
    type: log
    message: "humain"
    next: fin
  - id: fin
    type: end
"""


def suivantes(ev):
    return [s for s in etapes_demarrees(ev) if s in ("code", "doc", "humain")]


class Consigne(Base):

    def test_prompt_complet(self):
        """le prompt contient la question et tous les choix"""
        with FauxCSAgent(['{"choix": "doc", "raison": "x"}']) as agent:
            lancer(workflow(agent))
        self.assertTrue(agent.prompts, "À FAIRE : aucune question envoyée (type route absent)")
        p = agent.prompts[0]
        for attendu in ("Quel traitement", "code", "doc", "humain", "question sur la documentation"):
            self.assertIn(attendu, p)


if __name__ == "__main__":
    unittest.main()
