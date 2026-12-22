import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class SetReplace(Base):

    def test_replace_avec_gabarit(self):
        """set: remplace la valeur par le gabarit résolu"""
        m, ev, _ = lancer("""
name: r
state:
  dernier: {type: string, reduce: replace}
steps:
  - id: a
    type: transform
    expression: "'bonjour'"
    set:
      dernier: "{{a.output}}"
  - id: fin
    type: end
""")
        self.assertEqual(m.ctx.get("state", {}).get("dernier"), "bonjour")

    def test_conversion_de_type(self):
        """la valeur est convertie selon le type déclaré"""
        m, ev, _ = lancer("""
name: t
state:
  n: {type: integer, reduce: replace}
steps:
  - id: a
    type: transform
    expression: "'42'"
    set:
      n: "{{a.output}}"
""")
        self.assertEqual(m.ctx.get("state", {}).get("n"), 42)

    def test_etape_sautee(self):
        """une étape sautée n'applique pas set:"""
        m, ev, _ = lancer("""
name: s
state:
  v: {type: string, reduce: replace, default: "avant"}
steps:
  - id: a
    type: transform
    expression: "'apres'"
    skip_if: "1 == 1"
    set:
      v: "{{a.output}}"
""")
        self.assertEqual(m.ctx.get("state", {}).get("v"), "avant")



if __name__ == "__main__":
    unittest.main()
