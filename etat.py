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
import re

import jsonlogic

# type → valeur de départ sans `default`
TYPES = {"string": "", "integer": 0, "number": 0, "boolean": False, "list": [], "dict": {}}

# règle de fusion → types de variable qui l'acceptent
REGLES = {"replace": tuple(TYPES), "append": ("list",), "add": ("integer", "number"), "merge": ("dict",)}

CLES = ("type", "reduce", "default", "description")
_NOM_RE = re.compile(r"[^\W\d][\w-]*")                         # lisible dans {{state.nom}} : ni point, ni espace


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


def nom_valide(nom: str) -> bool:
    """Le nom se lit-il dans un gabarit, comme {{state.nom}} ?"""
    return bool(_NOM_RE.fullmatch(nom))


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


# ── contrôle avant l'exécution (schema.check) ─────────────────────────────────
def verifier_declaration(nom, decl) -> list:
    """Problèmes d'une ligne du bloc `state:` : [(niveau, message)], niveau = 'error' | 'warn'."""
    ou = f"variable d'état « {nom} »"
    if not isinstance(nom, str) or not nom_valide(nom):
        return [("error", f"{ou} : le nom doit commencer par une lettre et ne contenir que lettres, chiffres, _ et - "
                          f"(entre guillemets si YAML le lit autrement, comme on ou yes)")]
    if not isinstance(decl, dict):
        return [("error", f"{ou} : attendu {{type: …, reduce: …, default: …}}")]
    problemes = [("warn", f"{ou} : clé « {cle} » inconnue, elle sera ignorée (clés : {', '.join(CLES)})")
                 for cle in decl if cle not in CLES]
    type_, regle = decl.get("type"), decl.get("reduce", "replace")
    type_connu = isinstance(type_, str) and type_ in TYPES
    if "type" not in decl:
        problemes.append(("error", f"{ou} : « type » manquant (types : {', '.join(TYPES)})"))
    elif not type_connu:
        problemes.append(("error", f"{ou} : type « {type_} » inconnu (types : {', '.join(TYPES)})"))
    if not isinstance(regle, str) or regle not in REGLES:
        problemes.append(("error", f"{ou} : règle « reduce: {regle} » inconnue (règles : {', '.join(REGLES)})"))
    elif type_connu and type_ not in REGLES[regle]:
        problemes.append(("error", f"{ou} : « reduce: {regle} » ne s'applique pas au type {type_} "
                                   f"(seulement : {', '.join(REGLES[regle])})"))
    if type_connu and decl.get("default") is not None:
        if "{{" in json.dumps(donnee(decl["default"])):
            problemes.append(("warn", f"{ou} : les {{{{variables}}}} de « default » ne sont pas remplacées ; "
                                      f"utilisez « set » sur une étape"))
        try:
            convertir(decl["default"], type_)
        except ValueError as exc:
            problemes.append(("error", f"{ou} : default {exc}"))
    return problemes


# opérateurs dont le résultat peut être une liste ou un dictionnaire
_RENDENT_TOUT = {"var", "if", "?:", "and", "or"}


def verifier_valeur(nom: str, valeur, decl: dict) -> list:
    """Problèmes d'une ligne de `set:` vers une variable correctement déclarée : ce qui échouerait à coup sûr."""
    ou = f"set, variable « {nom} »"
    gabarit = "{{" in json.dumps(donnee(valeur))
    if jsonlogic.est_regle(valeur):
        operateur = next(iter(valeur))
        if decl["type"] in ("list", "dict") and decl.get("reduce") != "append" and operateur not in _RENDENT_TOUT:
            return [("error", f"{ou} : « {operateur} » est lu comme un opérateur JsonLogic, qui ne donne pas "
                              f"{_ATTENDUS[decl['type']]} ; pour une donnée, écrivez-la en texte JSON entre guillemets")]
        if gabarit:
            return [("warn", f"{ou} : les {{{{variables}}}} ne sont pas remplacées dans une règle JsonLogic ; "
                             f"utilisez {{\"var\": \"etape.output\"}}")]
    elif not gabarit:                             # valeur fixe : on connaît déjà le résultat
        try:
            fusionner(TYPES[decl["type"]], valeur, decl)
        except ValueError as exc:
            return [("error", f"{ou} : {exc}")]
    return []
