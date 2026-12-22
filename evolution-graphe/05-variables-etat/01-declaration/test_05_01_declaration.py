import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class Declaration(Base):

    def test_valeurs_initiales(self):
        """chaque variable reçoit sa valeur initiale"""
        m, ev, _ = lancer("""
name: d
state:
  essais: {type: list, reduce: append}
  compte: {type: integer, reduce: add}
  ok: {type: boolean, reduce: replace, default: true}
steps:
  - id: fin
    type: end
""")
        self.assertEqual(m.ctx.get("state"), {"essais": [], "compte": 0, "ok": True})



if __name__ == "__main__":
    unittest.main()
