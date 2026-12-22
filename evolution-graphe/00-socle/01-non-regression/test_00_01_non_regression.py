import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class NonRegression(Base):

    def test_next_if_choisit_la_premiere_branche_vraie(self):
        """next_if suit la première branche vraie (ROUGE -> escalade)"""
        m, ev, _ = lancer("""
name: routage
steps:
  - id: statut
    type: transform
    expression: "'ROUGE'"
    next_if:
      - when: {"==": [{"var": "statut.output"}, "ROUGE"]}
        goto: escalade
      - goto: fin
  - id: autre
    type: log
    message: "ne doit pas s'exécuter"
  - id: escalade
    type: log
    message: "escalade"
    next: fin
  - id: fin
    type: end
""")
        self.assertEqual(etapes_demarrees(ev), ["statut", "escalade", "fin"])

    def test_branche_par_defaut(self):
        """une branche sans when sert de défaut"""
        m, ev, _ = lancer("""
name: defaut
steps:
  - id: statut
    type: transform
    expression: "'VERT'"
    next_if:
      - when: {"==": [{"var": "statut.output"}, "ROUGE"]}
        goto: escalade
      - goto: fin
  - id: escalade
    type: log
    message: "x"
  - id: fin
    type: end
""")
        self.assertEqual(etapes_demarrees(ev), ["statut", "fin"])

    def test_boucle_infinie_arretee_par_max_step_runs(self):
        """une boucle sans fin est arrêtée par MAX_STEP_RUNS"""
        import engine
        m, ev, _ = lancer("""
name: boucle
steps:
  - id: a
    type: transform
    expression: "'x'"
    next: a
""")
        self.assertTrue("workflow_error" in types_evenements(ev))
        self.assertEqual(etapes_demarrees(ev).count("a"), engine.MAX_STEP_RUNS)

    def test_ctx_contient_le_resultat_de_chaque_etape(self):
        """chaque étape écrit son résultat dans ctx[id]"""
        m, ev, _ = lancer("""
name: ctx
steps:
  - id: a
    type: transform
    expression: "'bonjour'"
  - id: fin
    type: end
    message: "{{a.output}}"
""")
        self.assertEqual(m.ctx["a"]["output"], "bonjour")
        self.assertEqual(m.ctx["fin"]["output"], "bonjour")



if __name__ == "__main__":
    unittest.main()
