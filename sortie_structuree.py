"""
sortie_structuree.py — réponse JSON vérifiée d'un LLM (mot-clé `output_schema`)
───────────────────────────────────────────────────────────────────────────────
Sans dépendance externe, utilisable par tout nœud qui interroge CSAgent :

    valider(donnees, schema)            → liste des erreurs en français ([] si conforme)
    extraire_json(texte)                → le JSON contenu dans une réponse, None s'il n'y en a pas
    consigne(prompt, schema, erreurs)   → le prompt suivi de la demande de répondre en JSON conforme

Le schéma est un sous-ensemble de JSON Schema : type, required, properties, enum, minimum, maximum, items.
"""

import json
import re

# ── types gérés ───────────────────────────────────────────────────────────────
_ARTICLES = {"object": "un objet", "string": "un texte", "integer": "un entier", "number": "un nombre",
             "boolean": "un booléen", "array": "une liste"}
TYPES = tuple(_ARTICLES)


def _est_nombre(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)      # en Python, True est aussi un int


def _est_du_type(v, nom: str) -> bool:
    if nom == "integer":
        return isinstance(v, int) and not isinstance(v, bool)
    if nom == "number":
        return _est_nombre(v)
    return isinstance(v, {"object": dict, "string": str, "boolean": bool, "array": list}[nom])


def _egal(a, b) -> bool:
    return a == b and isinstance(a, bool) == isinstance(b, bool)        # sinon True serait égal à 1


def _court(v, limite: int = 60) -> str:
    texte = json.dumps(v, ensure_ascii=False, default=str)
    return texte if len(texte) <= limite else texte[:limite - 1] + "…"


# ── validation ────────────────────────────────────────────────────────────────
def valider(donnees, schema: dict, chemin: str = "") -> list:
    """Erreurs de `donnees` par rapport à `schema`, une phrase par erreur, précédée du chemin du champ
    (« urgence : 7 > maximum 5 », « tags[0] : … ») ; [] si tout est conforme."""
    nom = chemin or "réponse"
    attendu = schema.get("type")
    if attendu and not _est_du_type(donnees, attendu):
        return [f"{nom} : {_court(donnees)} n'est pas {_ARTICLES[attendu]} ({attendu})"]

    erreurs = []
    if "enum" in schema and not any(_egal(donnees, v) for v in schema["enum"]):
        erreurs.append(f"{nom} : {_court(donnees)} hors de la liste {_court(schema['enum'], 200)}")
    if _est_nombre(donnees):
        if "minimum" in schema and donnees < schema["minimum"]:
            erreurs.append(f"{nom} : {donnees} < minimum {schema['minimum']}")
        if "maximum" in schema and donnees > schema["maximum"]:
            erreurs.append(f"{nom} : {donnees} > maximum {schema['maximum']}")
    if isinstance(donnees, dict):
        prefixe = f"{chemin}." if chemin else ""
        for cle in schema.get("required") or []:
            if cle not in donnees:
                erreurs.append(f"{prefixe}{cle} : champ obligatoire manquant")
        for cle, sous_schema in (schema.get("properties") or {}).items():
            if cle in donnees:
                erreurs += valider(donnees[cle], sous_schema, f"{prefixe}{cle}")
    if isinstance(donnees, list) and "items" in schema:
        for i, element in enumerate(donnees):
            erreurs += valider(element, schema["items"], f"{chemin}[{i}]")
    return erreurs


# ── extraction ────────────────────────────────────────────────────────────────
# Bloc ``` … ``` dont les clôtures sont en début de ligne (une valeur JSON ne contient pas de vrai retour à la
# ligne : une clôture ne peut donc pas s'y cacher). Un bloc jamais refermé va jusqu'à la fin du texte.
_BLOC_RE = re.compile(r"^[ \t]*```[ \t]*(\w*)[^\n]*\n(.*?)(?:^[ \t]*```[ \t]*$|\Z)", re.MULTILINE | re.DOTALL)
_ILLISIBLE = object()


def _constante_refusee(nom):
    raise ValueError(f"{nom} n'est pas du JSON")         # json.loads accepterait NaN et Infinity


_decodeur = json.JSONDecoder(parse_constant=_constante_refusee)


def _lire(texte: str):
    try:
        return _decodeur.decode(texte)
    except (ValueError, RecursionError):
        return _ILLISIBLE


def _fin_accolade(texte: str, debut: int) -> int:
    """Position qui suit l'accolade fermant celle de `debut` (celles des chaînes "…" ne comptent pas) ; -1 si aucune."""
    niveau, dans_chaine, i = 0, False, debut
    while i < len(texte):
        c = texte[i]
        if dans_chaine:
            if c == "\\":
                i += 1
            elif c == '"':
                dans_chaine = False
        elif c == '"':
            dans_chaine = True
        elif c == "{":
            niveau += 1
        elif c == "}":
            niveau -= 1
            if niveau == 0:
                return i + 1
        i += 1
    return -1


def _dernier_objet(texte: str):
    """Dernier objet {…} lisible du texte. Une accolade jamais refermée (réponse coupée) rend le tout illisible :
    mieux vaut redemander que prendre un morceau d'objet ou une version antérieure."""
    trouve, debut = _ILLISIBLE, texte.find("{")
    while debut != -1:
        fin = _fin_accolade(texte, debut)
        if fin == -1:
            return _ILLISIBLE
        objet = _lire(texte[debut:fin])
        if objet is not _ILLISIBLE:
            trouve = objet
        debut = texte.find("{", fin)
    return trouve


def extraire_json(texte: str):
    """JSON contenu dans la réponse d'un LLM : le texte entier, sinon le dernier bloc ```json (ou ``` sans
    langage), sinon le dernier objet {…}. None si rien n'est lisible."""
    texte = str(texte or "")
    valeur = _lire(texte)
    if valeur is _ILLISIBLE:
        blocs = [(langage.lower(), contenu) for langage, contenu in _BLOC_RE.findall(texte)]
        for langage, contenu in reversed(blocs):
            if langage not in ("json", ""):
                continue
            valeur = _lire(contenu)
            if valeur is not _ILLISIBLE:
                break
            if langage == "json":                         # le dernier bloc json fait foi, même mal écrit
                return None
    if valeur is _ILLISIBLE:
        valeur = _dernier_objet(texte)
    return None if valeur is _ILLISIBLE else valeur


# ── consigne ──────────────────────────────────────────────────────────────────
def consigne(prompt: str, schema: dict, erreurs: list | None = None) -> str:
    """Le prompt d'origine, puis la demande de répondre par un objet JSON conforme à `schema`.
    `erreurs` (relance) : ce qui n'allait pas dans la réponse précédente."""
    parties = [
        prompt,
        "Ta réponse finale doit être un seul objet JSON, dans un bloc ```json, sans texte autour, conforme à ce schéma :",
        "```json\n" + json.dumps(schema, ensure_ascii=False, indent=2, default=str) + "\n```",
    ]
    if erreurs:
        parties.append("Ta réponse précédente n'était pas conforme :\n" + "\n".join(f"- {e}" for e in erreurs)
                       + "\nSi le travail demandé est déjà fait, ne le refais pas : corrige seulement la réponse JSON.")
    return "\n\n".join(parties)
