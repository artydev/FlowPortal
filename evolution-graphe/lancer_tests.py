"""Lance les tests intermédiaires de evolution-graphe/ et affiche l'avancement.

    python evolution-graphe/lancer_tests.py                     # toutes les étapes
    python evolution-graphe/lancer_tests.py 01-max-visits       # une étape
    python evolution-graphe/lancer_tests.py 01-max-visits/02-limite   # une sous-étape
    python evolution-graphe/lancer_tests.py -v 02               # préfixe accepté, détail des échecs
    python evolution-graphe/lancer_tests.py --json bilan.json   # écrit aussi le bilan en JSON

Chaque sous-étape est classée :
    OK        tous ses tests passent
    À FAIRE   au moins un test échoue (fonction absente ou comportement pas encore conforme)
    ERREUR    un test plante (exception inattendue) : à regarder en premier
    MANUEL    pas de test automatique, voir la vérification manuelle du README
"""

import contextlib
import io
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))


def sous_etapes(filtre: str | None):
    for etape in sorted(p for p in ICI.iterdir() if p.is_dir() and p.name[:2].isdigit()):
        for se in sorted(p for p in etape.iterdir() if p.is_dir() and p.name[:2].isdigit()):
            rel = f"{etape.name}/{se.name}"
            if filtre and not (rel.startswith(filtre) or etape.name.startswith(filtre)):
                continue
            yield etape.name, se


def lancer(dossier: Path, verbeux: bool):
    fichiers = list(dossier.glob("test_*.py"))
    if not fichiers:
        return "MANUEL", 0, 0, ""
    suite = unittest.defaultTestLoader.discover(str(dossier), pattern="test_*.py", top_level_dir=str(dossier))
    flux = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()):          # le moteur affiche beaucoup : on le fait taire
        res = unittest.TextTestRunner(stream=flux, verbosity=2 if verbeux else 1).run(suite)
    total = res.testsRun
    rates = {t.id().split(" ")[0] for t, _ in res.failures + res.errors}   # sous-tests regroupés
    ok = total - len(rates)
    statut = "ERREUR" if res.errors else ("À FAIRE" if res.failures else "OK")
    return statut, ok, total, flux.getvalue()


def main(argv):
    verbeux = "-v" in argv
    sortie_json = None
    if "--json" in argv:
        i = argv.index("--json")
        sortie_json = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    args = [a for a in argv if a != "-v"]
    resultats = {}
    filtre = args[0].rstrip("/") if args else None
    lignes, bilan = [], {"OK": 0, "À FAIRE": 0, "ERREUR": 0, "MANUEL": 0}
    etape_courante = None
    for etape, se in sous_etapes(filtre):
        statut, ok, total, sortie = lancer(se, verbeux)
        bilan[statut] += 1
        resultats[f"{etape}/{se.name}"] = [statut, ok, total]
        if etape != etape_courante:
            print(f"\n{etape}")
            etape_courante = etape
        compte = f"{ok}/{total}" if total else "-"
        print(f"  {statut:<8} {compte:>6}  {se.name}")
        if verbeux and statut in ("À FAIRE", "ERREUR"):
            lignes.append((f"{etape}/{se.name}", sortie))
    print(f"\nBilan : {bilan['OK']} OK · {bilan['À FAIRE']} à faire · {bilan['ERREUR']} en erreur · "
          f"{bilan['MANUEL']} manuelles")
    if sortie_json:
        import json
        Path(sortie_json).write_text(json.dumps(resultats, ensure_ascii=False, indent=1), encoding="utf-8")
    for nom, sortie in lignes:
        print(f"\n{'═' * 70}\n{nom}\n{'═' * 70}\n{sortie}")
    return 1 if bilan["ERREUR"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
