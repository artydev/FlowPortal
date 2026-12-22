import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class GrapheRoute(Base):

    def test_aretes_route(self):
        """une arête route par choix"""
        from portal import Portal
        wdir = self.dossier / "workflows"
        wdir.mkdir()
        (wdir / "r.yaml").write_text("""
name: r
steps:
  - id: r
    type: route
    question: "?"
    choices: {a: "premier", b: "second"}
    default: a
  - id: a
    type: end
  - id: b
    type: end
""", encoding="utf-8")
        portal = Portal(wdir, self.dossier / "runs.jsonl", mcp_config="mcp.json", base_dir=self.dossier)
        if not hasattr(portal, "graph"):
            self.fail("À FAIRE : Portal.graph absent (étape 03)")
        g = portal.graph("r.yaml")
        route = {(e["from"], e["to"]) for e in g["edges"] if e["kind"] == "route"}
        self.assertEqual(route, {("r", "a"), ("r", "b")})
        self.assertEqual({n["id"]: n["shape"] for n in g["nodes"]}["r"], "decision")



if __name__ == "__main__":
    unittest.main()
