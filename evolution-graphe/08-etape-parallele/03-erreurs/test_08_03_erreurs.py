import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


BASE = """
name: p
steps:
  - id: collecte
    type: parallel
{extra}
    branches:
      ok: {type: transform, expression: "'A'"}
      ko: {type: python, code: "raise SystemExit(1)"}
  - id: fin
    type: end
"""


class Erreurs(Base):

    def test_etape_en_erreur(self):
        """une branche en échec met l'étape en erreur et arrête le workflow"""
        m, ev, _ = lancer(BASE.replace("{extra}", ""))
        self.assertEqual(m.ctx.get("collecte", {}).get("status"), "error")
        self.assertEqual(m.ctx.get("collecte", {}).get("ok", {}).get("output"), "A")
        self.assertNotIn("fin", etapes_demarrees(ev))

    def test_continue_on_error(self):
        """avec continue_on_error, le workflow continue"""
        m, ev, _ = lancer(BASE.replace("{extra}", "    continue_on_error: true"))
        self.assertEqual(m.ctx.get("collecte", {}).get("ko", {}).get("status"), "error")
        self.assertIn("fin", etapes_demarrees(ev))



if __name__ == "__main__":
    unittest.main()
