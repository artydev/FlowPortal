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


class Choix(Base):

    def test_suit_le_choix(self):
        """le choix du LLM désigne l'étape suivante"""
        with FauxCSAgent(['{"choix": "doc", "raison": "question de procédure"}']) as agent:
            m, ev, _ = lancer(workflow(agent))
        self.assertEqual(suivantes(ev), ["doc"])

    def test_raison_dans_ctx(self):
        """la raison donnée est gardée dans ctx"""
        with FauxCSAgent(['{"choix": "code", "raison": "trace d\'erreur Python"}']) as agent:
            m, ev, _ = lancer(workflow(agent))
        self.assertEqual(m.ctx.get("aiguillage", {}).get("raison"), "trace d'erreur Python")


if __name__ == "__main__":
    unittest.main()
