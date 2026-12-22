import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class Schema(unittest.TestCase):

    def test_type_connu(self):
        """le type workflow est connu"""
        y = "name: s\nsteps:\n  - id: a\n    type: workflow\n    path: x.yaml\n"
        self.assertEqual(erreurs(y), [])

    def test_path_obligatoire(self):
        """path est obligatoire"""
        y = "name: s\nsteps:\n  - id: a\n    type: workflow\n"
        self.assertTrue([m for m in erreurs(y) if "path" in m])

    def test_inputs_dictionnaire(self):
        """inputs doit être un dictionnaire"""
        y = "name: s\nsteps:\n  - id: a\n    type: workflow\n    path: x.yaml\n    inputs: [1, 2]\n"
        self.assertTrue([m for m in erreurs(y) if "inputs" in m])



if __name__ == "__main__":
    unittest.main()
