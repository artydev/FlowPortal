import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


YAML = """
name: relance
steps:
  - id: analyse
    type: agent
    prompt: "Classe"
    {agent}
    output_schema:
      type: object
      required: [urgence]
      properties:
        urgence: {{type: integer}}
  - id: fin
    type: end
"""


class Relance(Base):

    def test_relance_reussie(self):
        """une première réponse invalide est relancée une fois"""
        with FauxCSAgent(["désolé, je ne sais pas", '{"urgence": 2}']) as agent:
            m, ev, _ = lancer(YAML.format(agent=agent.etape()))
        self.assertEqual(len(agent.prompts), 2)
        self.assertEqual(m.ctx["analyse"].get("data"), {"urgence": 2})
        self.assertEqual(m.ctx["analyse"]["status"], "ok")

    def test_echec_final(self):
        """deux réponses invalides : status error"""
        with FauxCSAgent(["non", '{"urgence": "haute"}']) as agent:
            m, ev, _ = lancer(YAML.format(agent=agent.etape()))
        self.assertEqual(len(agent.prompts), 2)
        self.assertEqual(m.ctx["analyse"]["status"], "error")



if __name__ == "__main__":
    unittest.main()
