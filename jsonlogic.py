"""jsonlogic.py — évaluateur JsonLogic (https://jsonlogic.com), Python 3, sans dépendance.

Adapté du port `json-logic` 0.6.3 (MIT, Python 2 seulement) : mêmes opérateurs,
corrigé pour Python 3. Un opérateur inconnu lève ValueError ; `if` est paresseux.

    jsonlogic.apply({"!=": [{"var": "statut.output"}, "ROUGE"]}, ctx)
"""

from functools import reduce


def _truthy(a):
    return bool(a)  # JsonLogic JS : [] est faux, comme en Python


def _var(data, path, default=None):
    if path in ("", None):
        return data
    cur = data
    for key in str(path).split("."):
        if isinstance(cur, dict):
            if key not in cur:
                return default
            cur = cur[key]
        elif isinstance(cur, (list, tuple)) and key.lstrip("-").isdigit():
            try:
                cur = cur[int(key)]
            except IndexError:
                return default
        else:
            return default
    return cur


def _num(a):
    return float(a)


def _cmp(fn_ab):
    def op(a, b, c=None):
        if c is None:
            return fn_ab(a, b)
        return fn_ab(a, b) and fn_ab(b, c)   # forme « entre »
    return op


_OPS = {
    "==":  lambda a, b: a == b,
    "===": lambda a, b: type(a) is type(b) and a == b,   # strict : le type compte
    "!=":  lambda a, b: a != b,
    "!==": lambda a, b: not (type(a) is type(b) and a == b),
    ">":   lambda a, b: a > b,
    ">=":  lambda a, b: a >= b,
    "<":   _cmp(lambda a, b: a < b),
    "<=":  _cmp(lambda a, b: a <= b),
    "!":   lambda a: not _truthy(a),
    "!!":  lambda a: _truthy(a),
    "%":   lambda a, b: a % b,
    "?:":  lambda a, b, c: b if _truthy(a) else c,
    "in":  lambda a, b: a in b if isinstance(b, (str, list, tuple, dict)) else False,
    "cat": lambda *a: "".join(str(x) for x in a),
    "+":   lambda *a: reduce(lambda t, x: t + _num(x), a, 0.0),
    "*":   lambda *a: reduce(lambda t, x: t * _num(x), a, 1.0),
    "-":   lambda a, b=None: -_num(a) if b is None else _num(a) - _num(b),
    "/":   lambda a, b=None: a if b is None else _num(a) / _num(b),
    "min": lambda *a: min(a),
    "max": lambda *a: max(a),
    "count": lambda *a: sum(1 for x in a if _truthy(x)),
}

OPERATEURS = frozenset(_OPS) | {"var", "and", "or", "if"}       # ces quatre-là sont traités dans apply()


def est_regle(valeur) -> bool:
    """Vrai pour une règle (dictionnaire dont la seule clé est un opérateur), faux pour un dictionnaire de données."""
    return isinstance(valeur, dict) and len(valeur) == 1 and next(iter(valeur)) in OPERATEURS


def apply(rule, data=None):
    """Évalue `rule` (dict JsonLogic) sur `data`. Une valeur non-dict est renvoyée telle quelle."""
    if isinstance(rule, list):
        return [apply(r, data) for r in rule]
    if not isinstance(rule, dict):
        return rule
    if len(rule) != 1:
        raise ValueError("une règle JsonLogic a exactement une clé (l'opérateur)")
    op, values = next(iter(rule.items()))
    if not isinstance(values, (list, tuple)):
        values = [values]

    # opérateurs paresseux : on n'évalue que ce qui est nécessaire
    if op == "and":
        res = True
        for v in values:
            res = apply(v, data)
            if not _truthy(res):
                return res
        return res
    if op == "or":
        res = False
        for v in values:
            res = apply(v, data)
            if _truthy(res):
                return res
        return res
    if op in ("if", "?:"):
        vals = list(values)
        i = 0
        while i + 1 < len(vals):
            if _truthy(apply(vals[i], data)):
                return apply(vals[i + 1], data)
            i += 2
        return apply(vals[i], data) if i < len(vals) else None

    args = [apply(v, data) for v in values]
    if op == "var":
        return _var(data, *args[:2])
    if op not in _OPS:
        raise ValueError(f"opérateur JsonLogic inconnu : {op}")
    return _OPS[op](*args)


def variables(rule) -> list:
    """Chemins lus par une règle, sans l'évaluer : {"==": [{"var": "a.output"}, 1]} → ["a.output"]."""
    if isinstance(rule, (list, tuple)):
        return [chemin for r in rule for chemin in variables(r)]
    if not isinstance(rule, dict):
        return []
    out = []
    for op, values in rule.items():
        premier = values[0] if isinstance(values, (list, tuple)) and values else values
        if op == "var" and isinstance(premier, str):
            out.append(premier)
        out += variables(values)
    return out


# ── lecture d'une règle par un humain (libellés de la vue graphe) ─────────────
_INFIXES = {"==": "=", "===": "=", "!=": "≠", "!==": "≠", ">": ">", ">=": "≥", "<": "<", "<=": "≤",
            "in": "dans", "and": "et", "or": "ou", "+": "+", "-": "-", "*": "×", "/": "/", "%": "%"}


def resume(rule) -> str:
    """Résumé lisible d'une règle, sans l'évaluer : {"==": [{"var": "statut.output"}, "ROUGE"]} → « statut = ROUGE ».

    Ne lève jamais d'exception : une règle mal formée est rendue telle quelle."""
    if isinstance(rule, bool):
        return "vrai" if rule else "faux"
    if rule is None:
        return "rien"
    if rule == "":
        return "vide"
    if isinstance(rule, (list, tuple)):
        return ", ".join(resume(r) for r in rule)
    if not isinstance(rule, dict) or len(rule) != 1:
        return str(rule)
    op, values = next(iter(rule.items()))
    if not isinstance(values, (list, tuple)):
        values = [values]
    if op == "var":
        path = str(values[0]) if values else ""
        return path[:-len(".output")] if path.endswith(".output") else path
    args = [_operande(v, op) for v in values]
    if op == "!!" and len(args) == 1:
        return resume(values[0])
    if op == "!" and len(args) == 1:
        return f"non {args[0]}"
    if op in _INFIXES and len(args) > 1:
        return f" {_INFIXES[op]} ".join(args)
    return f"{op}({', '.join(args)})"


def _operande(value, op: str) -> str:
    """Opérande de `op`, entre parenthèses s'il contient lui-même un opérateur (sauf une comparaison dans et / ou)."""
    inner = next(iter(value)) if isinstance(value, dict) and len(value) == 1 else None
    simple = inner not in _INFIXES or (op in ("and", "or") and inner not in ("and", "or"))
    return resume(value) if simple else f"({resume(value)})"
