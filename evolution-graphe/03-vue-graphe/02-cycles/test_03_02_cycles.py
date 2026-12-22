import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


LINEAIRE = """
name: lineaire
steps:
  - id: a
    type: transform
    expression: "'x'"
  - id: porte
    type: human_approval
    on_approve: b
    on_reject: fin
  - id: b
    type: log
    message: "b"
    next: fin
  - id: fin
    type: end
"""

BOUCLE = """
name: boucle
steps:
  - id: tester
    type: transform
    expression: "'ko'"
    next_if:
      - when: {"==": [{"var": "tester.output"}, "ok"]}
        goto: fin
      - goto: corriger
  - id: corriger
    type: agent
    prompt: "corrige"
    max_visits: 3
    next: tester
  - id: fin
    type: end
"""


class Graphe(Base):

    def setUp(self):
        super().setUp()
        from portal import Portal
        (self.dossier / "workflows").mkdir()
        self.portal = Portal(self.dossier / "workflows", self.dossier / "runs.jsonl",
                             mcp_config="mcp.json", base_dir=self.dossier)
        for nom, texte in (("lineaire.yaml", LINEAIRE), ("boucle.yaml", BOUCLE)):
            (self.dossier / "workflows" / nom).write_text(texte, encoding="utf-8")

    def graphe(self, nom):
        if not hasattr(self.portal, "graph"):
            self.fail("À FAIRE : Portal.graph(nom) absent")
        return self.portal.graph(nom)

    @staticmethod
    def aretes(g):
        return {(e["from"], e["to"], e["kind"]) for e in g["edges"]}


class Cycles(Graphe):

    def test_cycle_detecte(self):
        """la boucle tester / corriger est un cycle"""
        g = self.graphe("boucle.yaml")
        self.assertEqual([set(c) for c in g["cycles"]], [{"tester", "corriger"}])

    def test_pas_de_cycle(self):
        """un workflow sans boucle n'a pas de cycle"""
        self.assertEqual(self.graphe("lineaire.yaml")["cycles"], [])

    def test_max_visits_expose(self):
        """max_visits est porté par le nœud"""
        noeuds = {n["id"]: n for n in self.graphe("boucle.yaml")["nodes"]}
        self.assertEqual(noeuds["corriger"].get("max_visits"), 3)
        self.assertIsNone(noeuds["tester"].get("max_visits"))


if __name__ == "__main__":
    unittest.main()
