"""
console.py — affichage dans le terminal, y compris depuis les branches d'une étape parallel.

Chaque appel écrit ses lignes d'un seul coup, pour que deux branches ne mélangent pas les leurs. Dans le fil d'une
branche, chaque ligne est précédée de la branche : « [meteo/paris]   ✓  … ».
"""

import re
import sys
import threading

_ANSI = re.compile(r"\033\[[0-9;]*m")
fil = threading.local()                           # fil.branche : id de la branche exécutée par ce fil


def en_branche() -> bool:
    return bool(getattr(fil, "branche", None))


def ecrire(texte="") -> None:
    """Comme print(texte)."""
    if en_branche():
        texte = "\n".join(f"  [{fil.branche}] {ligne}" for ligne in str(texte).split("\n") if _ANSI.sub("", ligne).strip())
        if not texte:
            return
    sys.stdout.write(f"{texte}\n")
