import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class GardeFous(Base):

    def test_appel_circulaire(self):
        """un workflow qui s'appelle lui-même est refusé"""
        m, ev, _ = lancer("""
name: moi
steps:
  - id: moi
    type: workflow
    path: wf.yaml
""")
        self.assertEqual(m.ctx.get("moi", {}).get("status"), "error")
        self.assertIn("circulaire", str(m.ctx.get("moi", {}).get("output", "")))

    def test_profondeur(self):
        """au-delà de 3 niveaux, l'appel est refusé"""
        chaine = {f"n{i}.yaml": f"name: n{i}\nsteps:\n  - id: s\n    type: workflow\n    path: n{i + 1}.yaml\n"
                  for i in range(1, 5)}
        chaine["n5.yaml"] = "name: n5\nsteps:\n  - id: fin\n    type: end\n"
        m, ev, _ = lancer("name: racine\nsteps:\n  - id: s\n    type: workflow\n    path: n1.yaml\n",
                          fichiers=chaine)
        self.assertEqual(m.ctx.get("s", {}).get("status"), "error")
        self.assertIn("profondeur", json.dumps(m.ctx.get("s", {}), ensure_ascii=False))

    def test_fichier_absent(self):
        """un sous-workflow absent donne une erreur claire"""
        m, ev, _ = lancer("""
name: p
steps:
  - id: appel
    type: workflow
    path: absent.yaml
""")
        self.assertEqual(m.ctx.get("appel", {}).get("status"), "error")
        self.assertIn("introuvable", str(m.ctx.get("appel", {}).get("output", "")))



if __name__ == "__main__":
    unittest.main()
