import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class CheminParcouru(Base):

    def test_path_enregistre(self):
        """l'enregistrement contient le chemin, répétitions comprises"""
        from portal import Portal
        wdir = self.dossier / "workflows"
        wdir.mkdir()
        texte = """
name: p
steps:
  - id: a
    type: transform
    expression: "'x'"
    next_if:
      - when: {">=": [{"var": "a.visits"}, 2]}
        goto: fin
      - goto: a
  - id: fin
    type: end
"""
        (wdir / "p.yaml").write_text(texte, encoding="utf-8")
        portal = Portal(wdir, self.dossier / "runs.jsonl", mcp_config="mcp.json", base_dir=self.dossier)
        rec = portal.recorder("p.yaml")
        from engine import WorkflowEngine
        WorkflowEngine(str(wdir / "p.yaml"), event_callback=rec.on_event).run()
        record = rec.finish()
        self.assertIn("path", record, "À FAIRE : path absent de l'enregistrement")
        self.assertEqual(record["path"], ["a", "a", "fin"])



if __name__ == "__main__":
    unittest.main()
