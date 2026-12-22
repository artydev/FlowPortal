import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


def workflow(agent, avec_schema=True):
    schema = """
    output_schema:
      type: object
      required: [categorie, urgence]
      properties:
        categorie: {enum: [bug, demande, question]}
        urgence: {type: integer, minimum: 1, maximum: 5}""" if avec_schema else ""
    return f"""
name: classement
steps:
  - id: analyse
    type: agent
    prompt: "Classe ce ticket"
    {agent.etape()}{schema}
    next_if:
      - when: {{">=": [{{"var": "analyse.data.urgence"}}, 4]}}
        goto: escalade
      - goto: normal
  - id: normal
    type: log
    message: "normal"
    next: fin
  - id: escalade
    type: log
    message: "escalade {{{{analyse.data.categorie}}}}"
  - id: fin
    type: end
"""


class IntegrationAgent(Base):

    def test_data_et_routage(self):
        """la réponse JSON va dans data et pilote next_if"""
        with FauxCSAgent(['Voici : {"categorie": "bug", "urgence": 4}']) as agent:
            m, ev, _ = lancer(workflow(agent))
        self.assertEqual(m.ctx["analyse"].get("data"), {"categorie": "bug", "urgence": 4})
        self.assertIn("escalade", etapes_demarrees(ev))

    def test_gabarit_sur_data(self):
        """{{analyse.data.categorie}} est utilisable dans un message"""
        with FauxCSAgent(['{"categorie": "bug", "urgence": 5}']) as agent:
            m, ev, _ = lancer(workflow(agent))
        self.assertEqual(m.ctx.get("escalade", {}).get("output"), "escalade bug")

    def test_consigne_envoyee(self):
        """le prompt envoyé contient la consigne JSON"""
        with FauxCSAgent(['{"categorie": "bug", "urgence": 1}']) as agent:
            lancer(workflow(agent))
        self.assertIn("JSON", agent.prompts[0])

    def test_sans_schema_inchange(self):
        """sans output_schema : prompt et résultat inchangés"""
        with FauxCSAgent(["texte libre"]) as agent:
            m, ev, _ = lancer(workflow(agent, avec_schema=False))
        self.assertEqual(agent.prompts, ["Classe ce ticket"])
        self.assertNotIn("data", m.ctx["analyse"])



if __name__ == "__main__":
    unittest.main()
