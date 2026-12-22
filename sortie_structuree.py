"""
sortie_structuree.py — réponse JSON vérifiée d'un LLM (mot-clé `output_schema`)
───────────────────────────────────────────────────────────────────────────────
Sans dépendance externe, utilisable par tout nœud qui interroge CSAgent :

    valider(donnees, schema)            → liste des erreurs en français ([] si conforme)

Le schéma est un sous-ensemble de JSON Schema : type, required, properties, enum, minimum, maximum, items.
"""

import json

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
