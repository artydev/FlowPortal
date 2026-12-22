import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class Reducteurs(Base):

    def test_append_dans_une_boucle(self):
        """append accumule une valeur par passage"""
        m, ev, _ = lancer("""
name: a
state:
  vus: {type: list, reduce: append}
steps:
  - id: a
    type: transform
    expression: "'x'"
    set:
      vus: "passage"
    next_if:
      - when: {"!!": [{"var": "state.vus.2"}]}
        goto: fin
      - goto: a
  - id: fin
    type: end
""")
        self.assertEqual(m.ctx.get("state", {}).get("vus"), ["passage"] * 3)

    def test_add(self):
        """add additionne"""
        m, ev, _ = lancer("""
name: add
state:
  total: {type: integer, reduce: add}
steps:
  - id: a
    type: transform
    expression: "'2'"
    set: {total: "{{a.output}}"}
  - id: b
    type: transform
    expression: "'5'"
    set: {total: "{{b.output}}"}
""")
        self.assertEqual(m.ctx.get("state", {}).get("total"), 7)

    def test_merge(self):
        """merge fusionne des dictionnaires"""
        m, ev, _ = lancer("""
name: merge
state:
  infos: {type: dict, reduce: merge}
steps:
  - id: a
    type: transform
    expression: "'x'"
    set: {infos: {"os": "linux"}}
  - id: b
    type: transform
    expression: "'y'"
    set: {infos: {"ram": "16G"}}
""")
        self.assertEqual(m.ctx.get("state", {}).get("infos"), {"os": "linux", "ram": "16G"})



if __name__ == "__main__":
    unittest.main()
