"""
sauvegarde.py — état d'un lancement, écrit au fil de l'exécution pour pouvoir le reprendre
──────────────────────────────────────────────────────────────────────────────────────────
Avec WorkflowEngine(…, checkpoint_dir=dossier), chaque lancement a son sous-dossier :

    <dossier>/<run_id>/state.json

state.json décrit le point de reprise, c'est-à-dire ce qu'il faut pour démarrer l'étape `current_id` :

    current_id   étape à exécuter (null : lancement terminé, rien à reprendre)
    en_cours     cette même étape si elle a commencé sans aller au bout, sinon null
    ctx          résultats des étapes déjà faites, entrées et variables d'état
    step_num     nombre d'étapes exécutées avant `current_id`
    visits       passages par étape avant `current_id`
    yaml_sha256  empreinte du workflow
    fichier, debut   nom du workflow et heure de départ (secondes), pour l'historique
"""

import hashlib
import json
import os
import re
from pathlib import Path

import etat as _etat

FICHIER = "state.json"
_RUN_ID = re.compile(r"[\w-]+")               # un seul nom de dossier : ni « / », ni « .. »


def empreinte(texte: str) -> str:
    """SHA-256 du texte d'un workflow. Le texte est lu avec des fins de ligne normalisées : passer de LF à CRLF ne
    compte pas comme une modification."""
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def _dossier_run(dossier, run_id) -> Path:
    if not _RUN_ID.fullmatch(str(run_id or "")):
        raise ValueError(f"identifiant de lancement invalide : « {run_id} »")
    return Path(dossier) / str(run_id)


def ecrire(dossier, run_id: str, contenu: dict) -> None:
    """Écrit state.json d'un seul coup (fichier temporaire puis remplacement) : une coupure pendant l'écriture laisse
    l'état précédent intact."""
    cible = _dossier_run(dossier, run_id) / FICHIER
    cible.parent.mkdir(parents=True, exist_ok=True)
    tmp = cible.with_name(FICHIER + ".tmp")
    # un caractère que UTF-8 ne sait pas écrire (demi-codet isolé) devient \udXXX, que JSON relit tel quel
    texte = json.dumps(_etat.donnee(contenu), ensure_ascii=False, indent=1)
    tmp.write_text(texte, encoding="utf-8", errors="backslashreplace")
    os.replace(tmp, cible)


def lire(dossier, run_id) -> dict | None:
    """Contenu de state.json, ou None s'il est absent ou illisible."""
    try:
        contenu = json.loads((_dossier_run(dossier, run_id) / FICHIER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return contenu if isinstance(contenu, dict) else None


def supprimer(dossier, run_id) -> None:
    """Efface la sauvegarde d'un lancement (sans erreur si elle n'existe pas)."""
    rep = _dossier_run(dossier, run_id)
    for nom in (FICHIER, FICHIER + ".tmp"):
        try:
            (rep / nom).unlink()
        except OSError:
            pass
    try:
        rep.rmdir()
    except OSError:
        pass
