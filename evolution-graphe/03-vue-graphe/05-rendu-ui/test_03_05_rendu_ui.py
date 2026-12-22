import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


class RenduUI(unittest.TestCase):

    def test_onglet_present(self):
        """ui/portal.html contient l'onglet Graphe"""
        html = (ROOT / "ui" / "portal.html").read_text(encoding="utf-8")
        self.assertIn('id="tab-graphe"', html, "À FAIRE : onglet Graphe absent de ui/portal.html")

    def test_pas_de_ressource_externe(self):
        """aucun script ou style chargé depuis Internet"""
        import re
        html = (ROOT / "ui" / "portal.html").read_text(encoding="utf-8")
        externes = re.findall(r'<(?:script|link)[^>]+(?:src|href)="https?://', html)
        self.assertEqual(externes, [])



if __name__ == "__main__":
    unittest.main()
