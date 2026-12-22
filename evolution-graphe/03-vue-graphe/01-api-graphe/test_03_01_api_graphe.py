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


class ApiGraphe(Graphe):

    def test_noeuds_dans_l_ordre(self):
        """les nœuds suivent l'ordre du YAML"""
        g = self.graphe("lineaire.yaml")
        self.assertEqual([n["id"] for n in g["nodes"]], ["a", "porte", "b", "fin"])

    def test_formes(self):
        """human_approval et next_if sont des décisions, end est une fin"""
        formes = {n["id"]: n["shape"] for n in self.graphe("lineaire.yaml")["nodes"]}
        self.assertEqual(formes, {"a": "step", "porte": "decision", "b": "step", "fin": "end"})
        formes = {n["id"]: n["shape"] for n in self.graphe("boucle.yaml")["nodes"]}
        self.assertEqual(formes["tester"], "decision")

    def test_aretes_lineaire(self):
        """sequence, approve, reject et next sont produits"""
        self.assertEqual(self.aretes(self.graphe("lineaire.yaml")), {
            ("a", "porte", "sequence"), ("porte", "b", "approve"), ("porte", "fin", "reject"),
            ("b", "fin", "next")})

    def test_aretes_conditionnelles(self):
        """chaque branche de next_if donne une arête condition, le défaut est libellé sinon"""
        g = self.graphe("boucle.yaml")
        cond = [e for e in g["edges"] if e["kind"] == "condition"]
        self.assertEqual({(e["from"], e["to"]) for e in cond}, {("tester", "fin"), ("tester", "corriger")})
        self.assertIn("sinon", [e.get("label") for e in cond])

    def test_workflow_inconnu(self):
        """un workflow inconnu lève PortalError"""
        from portal import PortalError
        if not hasattr(self.portal, "graph"):
            self.fail("À FAIRE : Portal.graph(nom) absent")
        with self.assertRaises(PortalError):
            self.portal.graph("absent.yaml")


if __name__ == "__main__":
    unittest.main()
