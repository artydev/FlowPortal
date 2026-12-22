import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class Execution(Base):

    def test_resultats_par_branche(self):
        """chaque branche a son résultat sous l'id de l'étape"""
        m, ev, _ = lancer("""
name: p
steps:
  - id: collecte
    type: parallel
    branches:
      a: {type: transform, expression: "'A'"}
      b: {type: transform, expression: "'B'"}
  - id: fin
    type: end
    message: "{{collecte.a.output}}-{{collecte.b.output}}"
""")
        self.assertEqual(m.ctx.get("fin", {}).get("output"), "A-B")
        self.assertEqual(m.ctx.get("collecte", {}).get("status"), "ok")



if __name__ == "__main__":
    unittest.main()
