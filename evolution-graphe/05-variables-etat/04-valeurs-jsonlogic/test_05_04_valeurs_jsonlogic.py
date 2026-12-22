import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class ValeursJsonLogic(Base):

    def test_regle_evaluee(self):
        """une règle JsonLogic est évaluée"""
        m, ev, _ = lancer("""
name: j
state:
  ok: {type: boolean, reduce: replace}
steps:
  - id: a
    type: transform
    expression: "'x'"
    set:
      ok: {"==": [{"var": "a.output"}, "x"]}
""")
        self.assertIs(m.ctx.get("state", {}).get("ok"), True)



if __name__ == "__main__":
    unittest.main()
