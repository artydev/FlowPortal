import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from _commun import *  # noqa: E402,F401,F403


import time


class Purge(Base):

    def test_garde_les_plus_recentes(self):
        """purger garde les N dossiers les plus récents"""
        purger = exiger("sauvegarde", "purger")
        for i in range(4):
            p = self.dossier / f"run{i}"
            p.mkdir()
            (p / "state.json").write_text("{}", encoding="utf-8")
            os.utime(p, (time.time() - (10 - i) * 60,) * 2)
        purger(self.dossier, garder=2)
        self.assertEqual(sorted(x.name for x in self.dossier.iterdir()), ["run2", "run3"])



if __name__ == "__main__":
    unittest.main()
