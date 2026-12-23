"""
sauvegarde.py — état d'un lancement, écrit au fil de l'exécution pour pouvoir le reprendre
──────────────────────────────────────────────────────────────────────────────────────────
Avec WorkflowEngine(…, checkpoint_dir=dossier), chaque lancement a son sous-dossier :

    <dossier>/<run_id>/state.json

(et, pendant l'exécution, un fichier `verrou` : voir Verrou). state.json décrit le point de reprise, c'est-à-dire ce qu'il faut pour démarrer l'étape `current_id` :

    current_id   étape à exécuter (null : lancement terminé, rien à reprendre)
    en_cours     cette même étape si elle a commencé sans aller au bout, sinon null
    ctx          résultats des étapes déjà faites, entrées et variables d'état
    step_num     nombre d'étapes exécutées avant `current_id`
    visits       passages par étape avant `current_id`
    yaml_sha256  empreinte du workflow
    masques      étapes et variables dont une valeur secrète a été remplacée par *** (voir masquer_ctx)
    entrees_perdues  entrées secrètes qu'il faudrait ressaisir : la reprise est alors impossible
    fichier, debut   nom du workflow et heure de départ (secondes), pour l'historique
"""

import errno
import hashlib
import json
import os
import re
import time
from pathlib import Path

import yaml

import etat as _etat
import masquage
import schema

FICHIER, VERROU = "state.json", "verrou"
DELAI_ECRITURE, DELAI_LECTURE = 3.0, 0.5       # secondes : attente d'un fichier occupé (voir _insister)
GARDER = 50                                   # sauvegardes gardées par purger() (décision D8)
# Étapes à effet de bord (décision D7) : interrompues, elles ont pu agir en partie. Les rejouer demande un accord.
# Un sous-workflow ou une étape parallel en fait partie s'il contient l'une d'elles (voir non_rejouable).
NON_REJOUABLES = ("shell", "python", "http_post", "file_write", "mcp_call", "agent")
_RUN_ID = re.compile(r"[\w-]+")               # un seul nom de dossier : ni « / », ni « .. »


def empreinte(texte: str) -> str:
    """SHA-256 du texte d'un workflow. Le texte est lu avec des fins de ligne normalisées : passer de LF à CRLF ne
    compte pas comme une modification."""
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def _dossier_run(dossier, run_id) -> Path:
    if not _RUN_ID.fullmatch(str(run_id or "")):
        raise ValueError(f"identifiant de lancement invalide : « {run_id} »")
    return Path(dossier) / str(run_id)


def _insister(action, delai: float):
    """Exécute `action`, en réessayant pendant `delai` secondes si le fichier est occupé.

    Windows refuse de remplacer, d'effacer ou de lire un fichier qu'un autre programme tient ouvert (« Accès refusé ») :
    l'antivirus ou l'indexation juste après une écriture, ou le portail qui lit l'état pendant que le moteur l'écrit."""
    fin, pause = time.monotonic() + delai, 0.01
    while True:
        try:
            return action()
        except PermissionError:
            if time.monotonic() + pause > fin:
                raise
        time.sleep(pause)
        pause = min(pause * 2, 0.2)


def ecrire(dossier, run_id: str, contenu: dict) -> None:
    """Écrit state.json d'un seul coup (fichier temporaire puis remplacement) : une coupure pendant l'écriture laisse
    l'état précédent intact."""
    cible = _dossier_run(dossier, run_id) / FICHIER
    cible.parent.mkdir(parents=True, exist_ok=True)
    tmp = cible.with_name(FICHIER + ".tmp")
    # un caractère que UTF-8 ne sait pas écrire (demi-codet isolé) devient \udXXX, que JSON relit tel quel
    texte = json.dumps(_etat.donnee(contenu), ensure_ascii=False, indent=1)
    tmp.write_text(texte, encoding="utf-8", errors="backslashreplace")
    _insister(lambda: os.replace(tmp, cible), DELAI_ECRITURE)


def masquer_ctx(ctx: dict, entrees: dict) -> dict:
    """{"ctx", "masques", "entrees_perdues"} : ctx sans valeur secrète, prêt à être écrit.

    entrees : bloc `inputs:` du workflow. Une entrée au nom secret n'est jamais écrite ; si elle a gardé la valeur du
    YAML, la reprise la relit là, sinon elle est perdue."""
    secretes = [k for k in entrees if masquage.nom_secret(k) and k in ctx
                and ctx[k].get("output") not in ("", "None")]              # laissée vide : rien à cacher
    secrets = masquage.valeurs_secretes(ctx[k].get("output", "") for k in secretes)
    propre, masques = {}, []
    for cle, valeur in _etat.donnee(ctx).items():
        if cle in secretes:
            continue
        propre[cle] = masquage.masquer(valeur, secrets)
        if propre[cle] != valeur:
            masques.append(cle)
    return {"ctx": propre, "masques": masques,
            "entrees_perdues": [k for k in secretes if ctx[k].get("output") != str(entrees[k])]}


def lire(dossier, run_id) -> dict | None:
    """Contenu de state.json, ou None s'il est absent ou illisible."""
    try:
        chemin = _dossier_run(dossier, run_id) / FICHIER
        contenu = json.loads(_insister(lambda: chemin.read_text(encoding="utf-8"), DELAI_LECTURE))
    except (OSError, ValueError):
        return None
    return contenu if isinstance(contenu, dict) else None


class DejaEnCours(Exception):
    """Un autre moteur (ce programme, ou une autre fenêtre du portail) exécute déjà ce lancement."""


class Verrou:
    """Verrou d'un lancement en cours d'exécution, posé par le système sur <run_id>/verrou.

    Il disparaît avec le programme, même tué ou planté : pas de « lancement en cours » fantôme après une coupure.
    Sur un disque qui ne gère pas les verrous (certains partages réseau), il est sans effet."""

    def __init__(self, dossier, run_id):
        chemin = _dossier_run(dossier, run_id) / VERROU
        chemin.parent.mkdir(parents=True, exist_ok=True)
        self._fichier = open(chemin, "a+b")
        try:
            self._poser()
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EAGAIN):
                self._fichier.close()
                raise DejaEnCours(run_id) from None

    def _poser(self):
        if os.name == "nt":
            import msvcrt
            self._fichier.seek(0)
            msvcrt.locking(self._fichier.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(self._fichier, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def liberer(self) -> None:
        self._fichier.close()                     # fermer le fichier lève le verrou


def en_cours_d_execution(dossier, run_id) -> bool:
    if not (_dossier_run(dossier, run_id) / VERROU).exists():
        return False
    try:
        Verrou(dossier, run_id).liberer()
    except DejaEnCours:
        return True
    except OSError:
        pass
    return False


class RepriseRefusee(Exception):
    """Reprise impossible ; le message, en français, est destiné à l'utilisateur.
    forcable : True si l'utilisateur peut passer outre (forcer=True), après avoir vérifié l'effet de l'étape."""

    def __init__(self, message: str, forcable: bool = False):
        super().__init__(message)
        self.forcable = forcable


def non_rejouable(step: dict, dossier_workflow) -> bool:
    """L'étape a-t-elle pu agir hors du workflow avant d'être interrompue ?"""
    etapes = schema.etapes_incluses({"steps": [step]}, dossier_workflow)
    types = [s.get("type") for s in etapes]
    # L'agent d'une branche parallel est en lecture seule : le rejouer ne risque rien.
    lecteurs = sum(b.get("type") == "agent" for s in etapes for b in schema.etapes_des_branches(s))
    return types.count("agent") > lecteurs or any(t in NON_REJOUABLES for t in types if t != "agent")


def charger(dossier, run_id, texte: str, dossier_workflow, forcer: bool = False) -> dict:
    """État d'un lancement à reprendre avec le workflow `texte`, rangé dans `dossier_workflow`.
    Lève RepriseRefusee si la reprise n'est pas possible ; forcer=True accepte de rejouer une étape à effet de bord."""
    contenu = lire(dossier, run_id)
    if contenu is None:
        raise RepriseRefusee("aucune sauvegarde pour ce lancement : relancez le workflow")
    if not isinstance(contenu.get("ctx"), dict) or not isinstance(contenu.get("visits"), dict) \
            or not isinstance(contenu.get("step_num"), int):
        raise RepriseRefusee("la sauvegarde de ce lancement est abîmée : relancez le workflow")
    if contenu.get("yaml_sha256") != empreinte(texte):
        raise RepriseRefusee("le workflow a été modifié depuis ce lancement : relancez-le")
    if not contenu.get("current_id"):
        raise RepriseRefusee("ce lancement est terminé : il n'y a rien à reprendre")
    if contenu.get("entrees_perdues"):
        noms = ", ".join(f"« {nom} »" for nom in contenu["entrees_perdues"])
        raise RepriseRefusee(f"la valeur saisie pour {noms} est secrète et n'a pas été enregistrée : relancez le workflow")
    en_cours = contenu.get("en_cours")
    if en_cours and not forcer:
        steps = yaml.safe_load(texte)["steps"]
        step = next((s for i, s in enumerate(steps) if s.get("id", f"step_{i + 1}") == en_cours), {})
        if non_rejouable(step, dossier_workflow):
            raise RepriseRefusee(f"l'étape « {en_cours} » ({step.get('type')}) avait commencé sans aller au bout, et a pu "
                                 f"agir en partie : vérifiez son effet avant de la rejouer", forcable=True)
    return contenu


def supprimer(dossier, run_id) -> None:
    """Efface la sauvegarde d'un lancement (sans erreur si elle n'existe pas)."""
    rep = _dossier_run(dossier, run_id)
    try:                                          # celui-ci compte : resté là, il ferait refaire des étapes déjà faites
        _insister((rep / FICHIER).unlink, DELAI_ECRITURE)
    except OSError:
        pass
    for nom in (FICHIER + ".tmp", VERROU):
        try:
            (rep / nom).unlink()
        except OSError:
            pass
    try:
        rep.rmdir()
    except OSError:
        pass


def lister(dossier) -> list:
    """run_id des lancements sauvegardés, du plus ancien au plus récent (date de modification du dossier)."""
    try:
        reps = [r for r in Path(dossier).iterdir() if r.is_dir() and _RUN_ID.fullmatch(r.name)]
        return [r.name for r in sorted(reps, key=lambda r: r.stat().st_mtime)]
    except OSError:
        return []


def purger(dossier, garder: int = GARDER) -> None:
    """Ne garde que les `garder` sauvegardes les plus récentes. Un lancement en cours d'exécution n'est jamais effacé."""
    run_ids = lister(dossier)
    for run_id in run_ids[:max(0, len(run_ids) - garder)]:
        if not en_cours_d_execution(dossier, run_id):
            supprimer(dossier, run_id)
