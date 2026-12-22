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


class HorsListe(Base):

    def test_choix_inconnu(self):
        """un choix hors liste mène à default"""
        with FauxCSAgent(['{"choix": "autre", "raison": "?"}']) as agent:
            m, ev, _ = lancer(workflow(agent))
        self.assertEqual(suivantes(ev), ["humain"])

    def test_reponse_illisible(self):
        """une réponse sans JSON mène à default"""
        with FauxCSAgent(["je ne sais pas"]) as agent:
            m, ev, _ = lancer(workflow(agent))
        self.assertEqual(suivantes(ev), ["humain"])
        self.assertIn("workflow_warning", types_evenements(ev))


if __name__ == "__main__":
    unittest.main()
