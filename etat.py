"""
etat.py — variables d'état d'un workflow (mots-clés `state:` et `set:`)
───────────────────────────────────────────────────────────────────────
Un workflow déclare en tête de fichier des variables typées, qui gardent leur valeur d'un passage de boucle à l'autre :

    state:
      erreurs: {type: list, reduce: append}
      corrige: {type: boolean, default: false}

Elles sont rangées dans ctx["state"] et se lisent comme le résultat d'une étape : {{state.erreurs}},
{"var": "state.corrige"}.
"""

import json

# type → valeur de départ sans `default`
TYPES = {"string": "", "integer": 0, "number": 0, "boolean": False, "list": [], "dict": {}}

# règle de fusion → types de variable qui l'acceptent
REGLES = {"replace": tuple(TYPES), "append": ("list",), "add": ("integer", "number"), "merge": ("dict",)}


def donnee(valeur):
    """Copie d'une valeur, réduite aux types de JSON : une variable ne partage rien avec le résultat d'une étape, et
    l'état peut toujours être écrit dans un fichier."""
    if valeur is None or isinstance(valeur, (bool, int, float, str)):
        return valeur
    if isinstance(valeur, dict):
        return {str(cle): donnee(v) for cle, v in valeur.items()}
    if isinstance(valeur, (list, tuple, set, frozenset)):
        return [donnee(v) for v in valeur]
    return str(valeur)


def apercu(valeur) -> str:
    """Début d'une valeur, sur une ligne, pour la console et les messages d'erreur."""
    texte = valeur if isinstance(valeur, str) else json.dumps(valeur, ensure_ascii=False)
    texte = texte.replace("\n", " ⏎ ")
    return texte if len(texte) <= 60 else texte[:60] + "…"


def _nombre(valeur, entier: bool):
    if isinstance(valeur, str):
        try:
            valeur = int(valeur)
        except ValueError:
            valeur = float(valeur)
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        raise ValueError
    if isinstance(valeur, float):
        if valeur - valeur != 0:                  # infini ou NaN
            raise ValueError
        if entier:
            if not valeur.is_integer():
                raise ValueError
            return int(valeur)
    return valeur


def _booleen(valeur) -> bool:
    connu = {"true": True, "1": True, "false": False, "0": False}.get(str(valeur).strip().lower())
    if connu is None:
        raise ValueError
    return connu


def _conteneur(valeur, classe):
    if isinstance(valeur, str):                   # gabarit rendu en JSON, ou texte JSON écrit par un programme
        valeur = json.loads(valeur)
    if not isinstance(valeur, classe):
        raise ValueError
    return valeur


_ATTENDUS = {"integer": "un entier", "number": "un nombre", "boolean": "un booléen (true ou false)",
             "list": "une liste", "dict": "un dictionnaire"}


def convertir(valeur, type_):
    """Valeur convertie dans le type déclaré (« 3 » → 3 pour integer). ValueError, en français, si c'est impossible."""
    valeur = donnee(valeur)
    if type_ == "string":
        return json.dumps(valeur, ensure_ascii=False, separators=(",", ":")) if isinstance(valeur, (dict, list)) \
            else str(valeur)
    try:
        if type_ in ("integer", "number"):
            return _nombre(valeur, entier=type_ == "integer")
        if type_ == "boolean":
            return _booleen(valeur)
        return _conteneur(valeur, list if type_ == "list" else dict)
    except ValueError:
        raise ValueError(f"« {apercu(valeur)} » n'est pas {_ATTENDUS[type_]}") from None


def valeurs_initiales(declarations) -> dict:
    """{nom: valeur de départ} : `default`, sinon la valeur vide du type. Une déclaration invalide est ignorée ici :
    schema.check() la signale et bloque le lancement."""
    etat = {}
    for nom, decl in declarations.items() if isinstance(declarations, dict) else ():
        type_ = decl.get("type") if isinstance(decl, dict) else None
        if not isinstance(type_, str) or type_ not in TYPES:
            continue
        defaut = decl.get("default")
        try:
            etat[nom] = convertir(TYPES[type_] if defaut is None else defaut, type_)
        except ValueError:
            continue
    return etat


def fusionner(ancienne, valeur, declaration: dict):
    """Nouvelle valeur d'une variable, selon sa règle de fusion. ValueError si la valeur ne convient pas.
    `ancienne` n'est jamais modifiée."""
    regle = declaration.get("reduce", "replace")
    if regle == "append":
        return [*ancienne, donnee(valeur)]        # un seul élément, même si la valeur est une liste
    valeur = convertir(valeur, declaration["type"])
    if regle == "add":
        return ancienne + valeur
    if regle == "merge":
        return {**ancienne, **valeur}
    return valeur
