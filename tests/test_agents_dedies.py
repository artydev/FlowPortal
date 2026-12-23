"""Un CSAgent neuf par agent, jamais oublié (agents_dedies.py), avec un faux CSAgent."""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import agents_dedies as ad
import csagent_worker as cw
import nodes.agent_node as agent_node
from nodes import REGISTRY

COMMANDE = [sys.executable, str(ROOT / "tests" / "fake_csagent.py")]


def vivant(pid: int) -> bool:
    return bool(ad.naissance(pid))


def attendre(condition, delai=10.0) -> bool:
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        if condition():
            return True
        time.sleep(0.05)
    return False


class Cas(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.agents = self.dir / "tmp" / "agents"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CSAGENT_", "CSFLOW_", "FAKE_"))}
        patcher = mock.patch.dict(os.environ, {**env, "FAKE_MEM": "1"}, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def dedie(self, **kw):
        return ad.agent_dedie(self.dir, **{"command": COMMANDE, **kw})

    def fichiers(self) -> list:
        return sorted(p.suffix or "memoire" for p in self.agents.iterdir()) if self.agents.exists() else []

    def demander(self, agent) -> dict:
        return REGISTRY["agent"]({"prompt": "bonjour", "csagent_url": agent.url, "csagent_key": agent.cle, "timeout": 20})


class DemarrerArreterTests(Cas):
    def test_cycle_complet(self):
        avant = (agent_node.current_url(), agent_node.current_key(), agent_node.READY_WAIT)
        with self.dedie() as agent:
            pid = agent.proc.pid
            self.assertEqual(self.demander(agent)["output"], "réponse du faux CSAgent")
            self.assertTrue(vivant(pid))
        self.assertFalse(vivant(pid))
        self.assertFalse(cw.port_open(agent.url, 0.3))
        # le CSAgent principal du portail ne change pas
        self.assertEqual((agent_node.current_url(), agent_node.current_key(), agent_node.READY_WAIT), avant)

    def test_erreur_dans_le_bloc(self):
        with self.assertRaises(ZeroDivisionError):
            with self.dedie() as agent:
                1 / 0
        self.assertFalse(vivant(agent.proc.pid))

    def test_ligne_de_commande(self):
        os.environ.update(FAKE_LOG=str(self.dir / "fake.json"), CSAGENT_MODEL="mon-modele")
        with self.dedie(options=["--no-distill"]) as agent:
            vu = json.loads((self.dir / "fake.json").read_text(encoding="utf-8"))
        self.assertEqual(Path(vu["cwd"]).resolve(), self.dir.resolve())      # output/ et documents/ de FlowPortal
        self.assertEqual(vu["argv"][vu["argv"].index("--model") + 1], "mon-modele")
        self.assertEqual(vu["argv"][vu["argv"].index("--api-key") + 1], agent.cle)
        self.assertEqual(vu["argv"].count("--no-distill"), 2)                # la nôtre, puis celle de `options`


class MemoireJournalTests(Cas):
    def test_deux_agents_ne_partagent_rien(self):
        with self.dedie() as a, self.dedie() as b:
            for champ in ("url", "cle", "memoire", "journal", "fiche"):
                self.assertNotEqual(getattr(a, champ), getattr(b, champ), champ)
            self.assertNotEqual(a.proc.pid, b.proc.pid)
            self.assertTrue((a.memoire / "conversation.json").is_file())
            self.assertTrue((b.memoire / "conversation.json").is_file())
            b.cle = a.cle                                                     # la clé de l'un n'ouvre pas l'autre
            self.assertEqual(self.demander(b)["status"], "error")

    def test_agents_lances_ensemble_ont_des_ports_differents(self):
        with mock.patch.object(cw, "free_port", side_effect=[p := cw.free_port(), p, cw.free_port()]):
            with self.dedie() as a, self.dedie() as b:
                self.assertNotEqual(a.port, b.port)

    def test_tout_est_efface_apres_un_succes(self):
        with self.dedie():
            self.assertEqual(self.fichiers(), [".json", ".log", "memoire"])
        self.assertEqual(self.fichiers(), [])

    def test_le_journal_est_garde_apres_un_echec(self):
        with self.assertRaises(ValueError):
            with self.dedie():
                raise ValueError
        self.assertEqual(self.fichiers(), [".log"])

    def test_le_journal_est_garde_a_la_demande_ou_si_l_agent_meurt(self):
        with self.dedie() as agent:
            agent.echec = True
        with self.dedie() as agent:
            cw._kill_tree(agent.proc.pid, force=True)
            agent.proc.wait(5)
        self.assertEqual(self.fichiers(), [".log", ".log"])

    def test_les_vieux_journaux_sont_supprimes_sauf_celui_d_un_agent_actif(self):
        self.agents.mkdir(parents=True)
        for i in range(15):
            (self.agents / f"agent_20250101-0000{i:02}_aaaaaaaa.log").write_text("x")
        (self.agents / "agent_20250101-000000_aaaaaaaa.json").write_text("{}")
        with self.dedie() as agent:
            agent.echec = True
        restes = sorted(p.name for p in self.agents.glob("*.log"))
        self.assertEqual(len(restes), ad.GARDER_JOURNAUX + 1)
        self.assertIn("agent_20250101-000000_aaaaaaaa.log", restes)
        self.assertIn(agent.journal.name, restes)

    def test_le_nettoyage_du_csagent_principal_n_y_touche_pas(self):
        with self.dedie() as agent:
            self.assertIsNone(cw._MEMORY_RE.match(agent.nom))
            cw.prune_old_memories(self.agents, keep=0)
            self.assertTrue(agent.memoire.is_dir())


class AucunOubliTests(Cas):
    """Un autre FlowPortal est simulé par un second Python, qui lance un agent puis finit comme demandé."""

    def portail(self, fin: str):
        script = self.dir / "portail.py"
        script.write_text(textwrap.dedent(f"""
            import os, sys, threading, time
            sys.path.insert(0, {str(ROOT)!r})
            import agents_dedies as ad
            pret = threading.Event()
            def travail():
                with ad.agent_dedie({str(self.dir)!r}, command={COMMANDE!r}) as agent:
                    print(agent.proc.pid, flush=True)
                    pret.set()
                    time.sleep(60)
            threading.Thread(target=travail, daemon=True).start()
            pret.wait(30)
            {fin}
            """), encoding="utf-8")
        proc = subprocess.Popen([sys.executable, str(script)], stdout=subprocess.PIPE, stdin=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (proc.poll() is None and proc.kill(), proc.wait(5), proc.stdout.close(), proc.stdin.close()))
        pid = int(proc.stdout.readline())
        self.addCleanup(lambda: vivant(pid) and cw._kill_tree(pid, force=True))
        return proc, pid

    def test_fermeture(self):
        proc, pid = self.portail("sys.exit(0)")
        proc.wait(20)
        self.assertTrue(attendre(lambda: not vivant(pid)))
        self.assertEqual(self.fichiers(), [])

    def test_apres_un_plantage(self):
        proc, pid = self.portail("os._exit(1)")
        proc.wait(20)
        self.assertTrue(vivant(pid))                       # le plantage l'a bien laissé
        self.assertEqual(ad.nettoyer(self.dir), [pid])
        self.assertFalse(vivant(pid))
        self.assertEqual(self.fichiers(), [".log"])        # un plantage est un échec : le journal reste
        self.assertEqual(ad.nettoyer(self.dir), [])

    def test_autre_fenetre(self):
        proc, pid = self.portail("sys.stdin.readline()")
        self.assertEqual(ad.nettoyer(self.dir), [])
        self.assertTrue(vivant(pid))
        self.assertEqual(self.fichiers(), [".json", ".log", "memoire"])

    def fiche(self, **infos):
        self.agents.mkdir(parents=True, exist_ok=True)
        fiche = self.agents / "agent_20250101-000000_aaaaaaaa.json"
        fiche.with_suffix("").mkdir(exist_ok=True)
        fiche.write_text(json.dumps({"portail": os.getpid(), "portail_naissance": "1", **infos}), encoding="utf-8")
        return fiche

    def test_un_numero_de_processus_reutilise_n_est_pas_confondu(self):
        """Mêmes numéros que des processus vivants, mais nés à un autre moment : le FlowPortal d'origine a disparu, et le
        processus qui porte le numéro de l'agent est un étranger."""
        etranger = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        self.addCleanup(lambda: (etranger.kill(), etranger.wait(5)))
        fiche = self.fiche(pid=etranger.pid, naissance="1")
        self.assertEqual(ad.nettoyer(self.dir), [])
        self.assertIsNone(etranger.poll())
        self.assertFalse(fiche.exists())
        self.assertFalse(fiche.with_suffix("").exists())

    def test_dans_le_doute_rien_n_est_touche(self):
        fiche = self.fiche(pid=1234, naissance="1")
        with mock.patch.object(ad, "naissance", return_value=""):
            self.assertEqual(ad.nettoyer(self.dir), [])
        self.assertTrue(fiche.exists())
        fiche.write_text("pas du json", encoding="utf-8")
        self.assertEqual(ad.nettoyer(self.dir), [])
        self.assertTrue(fiche.exists())

    def test_naissance(self):
        proc = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
        ne = ad.naissance(proc.pid)
        self.assertTrue(ne)
        self.assertEqual(ad.naissance(proc.pid), ne)
        proc.communicate(b"\n")
        self.assertIsNone(ad.naissance(proc.pid))

    def test_plus_aucun_agent_apres_la_fermeture(self):
        self.addCleanup(setattr, ad, "_ferme", False)
        with self.dedie() as agent:
            ad.fermer()
            self.assertFalse(vivant(agent.proc.pid))
            with self.assertRaises(ad.AgentArrete):
                with self.dedie():
                    self.fail("un agent est parti après la fermeture")
        self.assertEqual(self.fichiers(), [])


class EchecDemarrageTests(Cas):
    def refus(self, **kw) -> str:
        with self.assertRaises(ad.AgentIndisponible) as cm:
            with self.dedie(**kw):
                self.fail("le bloc ne doit pas s'exécuter")
        self.assertNotIsInstance(cm.exception, ad.AgentArrete)
        return str(cm.exception)

    def test_programme_absent(self):
        os.environ["CSAGENT_BIN"] = str(self.dir / "nexiste-pas")
        self.assertIn("CSAGENT_BIN", self.refus(command=None))

    def test_programme_impossible_a_lancer(self):
        self.assertIn("pas pu être lancé", self.refus(command=[str(self.dir / "pas-un-programme")]))
        self.assertEqual(self.fichiers(), [])

    def test_arret_au_demarrage(self):
        os.environ["FAKE_MODE"] = "crash"
        message = self.refus()
        self.assertIn("code 3", message)
        self.assertIn("ALBERT_API_KEY manquante", message)
        journal = Path(message.rpartition("Journal complet : ")[2])
        self.assertIn("ALBERT_API_KEY manquante", journal.read_text(encoding="utf-8"))
        self.assertEqual(self.fichiers(), [".log"])

    def test_demarrage_trop_long(self):
        os.environ.update(FAKE_MODE="hang", CSFLOW_AGENT_START_TIMEOUT="1.5", FAKE_LOG=str(self.dir / "fake.json"))
        self.assertIn("ne répond pas après 1.5 s", self.refus())
        self.assertFalse(vivant(json.loads((self.dir / "fake.json").read_text(encoding="utf-8"))["pid"]))

    def test_csagent_url_n_empeche_pas_un_agent_dedie(self):
        os.environ["CSAGENT_URL"] = "http://localhost:9999"
        with self.dedie() as agent:
            self.assertEqual(self.demander(agent)["status"], "ok")


class LectureSeuleTests(Cas):
    def setUp(self):
        super().setUp()
        ad._sait_lire_seulement.clear()
        self.addCleanup(ad._sait_lire_seulement.clear)
        os.environ.update(FAKE_LOG=str(self.dir / "fake.json"), FAKE_AIDES=str(self.dir / "aides.txt"))

    def test_l_option_est_passee_a_csagent(self):
        with self.dedie(lecture_seule=True) as agent:
            self.assertEqual(self.demander(agent)["status"], "ok")
        self.assertIn("--read-only", json.loads((self.dir / "fake.json").read_text(encoding="utf-8"))["argv"])

    def test_un_agent_ordinaire_ne_change_pas(self):
        os.environ["FAKE_ANCIEN"] = "1"
        with self.dedie() as agent:
            self.assertEqual(self.demander(agent)["status"], "ok")
        self.assertNotIn("--read-only", json.loads((self.dir / "fake.json").read_text(encoding="utf-8"))["argv"])
        self.assertFalse((self.dir / "aides.txt").exists())

    def test_csagent_trop_ancien(self):
        os.environ["FAKE_ANCIEN"] = "1"
        with self.assertRaises(ad.AgentIndisponible) as cm:
            with self.dedie(lecture_seule=True):
                self.fail("le bloc ne doit pas s'exécuter")
        self.assertIn("trop ancien", str(cm.exception))
        self.assertIn("0.9.24", str(cm.exception))
        self.assertIn(COMMANDE[-1], str(cm.exception))                      # lequel remplacer, s'il y en a plusieurs
        self.assertFalse((self.dir / "fake.json").exists())                 # aucun agent n'a été lancé
        self.assertEqual(self.fichiers(), [])

    def test_programme_qui_ne_repond_pas(self):
        muet = [sys.executable, "-c", "import time; time.sleep(60)"]
        with mock.patch.object(ad, "DELAI_AIDE", 0.5), self.assertRaises(ad.AgentIndisponible) as cm:
            with self.dedie(command=muet, lecture_seule=True):
                self.fail("le bloc ne doit pas s'exécuter")
        self.assertIn("pas pu être vérifié", str(cm.exception))

    def test_la_verification_n_est_faite_qu_une_fois_par_version(self):
        programme = self.dir / "csagent.py"
        programme.write_text("import os, sys\nopen(os.environ['FAKE_AIDES'], 'a').write('aide\\n')\nprint('--read-only')\n")
        commande = [sys.executable, str(programme)]
        ad.exiger_lecture_seule(commande)
        ad.exiger_lecture_seule(commande)
        self.assertEqual((self.dir / "aides.txt").read_text().count("aide"), 1)
        programme.write_text("print('ancienne version remise en place')\n")  # portail ouvert, CSAgent remplacé
        with self.assertRaises(ad.AgentIndisponible):
            ad.exiger_lecture_seule(commande)


class ArretPendantDemarrageTests(Cas):
    def test_arreter_avant_que_l_agent_reponde(self):
        os.environ.update(FAKE_MODE="hang", FAKE_LOG=str(self.dir / "fake.json"))
        cancel, arret = threading.Event(), []

        def arreter():
            attendre(lambda: (self.dir / "fake.json").exists() and (self.dir / "fake.json").stat().st_size)
            arret.append(time.monotonic())
            cancel.set()
        threading.Thread(target=arreter, daemon=True).start()
        with self.assertRaises(ad.AgentArrete):
            with self.dedie(cancel=cancel):
                self.fail("le bloc ne doit pas s'exécuter")
        self.assertLess(time.monotonic() - arret[0], 3)
        self.assertFalse(vivant(json.loads((self.dir / "fake.json").read_text(encoding="utf-8"))["pid"]))
        self.assertEqual(self.fichiers(), [])              # un arrêt demandé n'est pas un échec


if __name__ == "__main__":
    unittest.main()
