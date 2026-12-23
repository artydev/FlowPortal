"""
masquage.py — valeurs secrètes remplacées par *** dans ce que FlowPortal écrit sur le disque
(historique runs.jsonl, sauvegardes state.json).

Une variable d'environnement, ou une entrée de workflow, est secrète d'après son nom : *_API_KEY, *TOKEN*, *PASSWORD*…
Une valeur de moins de 8 caractères n'est pas cherchée dans les textes : elle s'y trouverait par hasard.
"""

import os
import re

NOM_SECRET = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|PASSWD|PWD", re.I)
PAS_SECRETES = ("PWD", "OLDPWD")              # dossier courant du terminal (Linux, Git Bash), pas un mot de passe
LONGUEUR_MIN = 8
MASQUE = "***"


def nom_secret(nom) -> bool:
    return str(nom) not in PAS_SECRETES and bool(NOM_SECRET.search(str(nom)))


def valeurs_secretes(autres=()) -> list:
    """Valeurs à masquer : variables d'environnement secrètes, plus `autres`. Les plus longues d'abord, pour qu'un
    secret contenu dans un autre n'en laisse pas un morceau visible."""
    valeurs = {v for k, v in os.environ.items() if nom_secret(k)} | {str(v) for v in autres}
    return sorted((v for v in valeurs if len(v) >= LONGUEUR_MIN), key=len, reverse=True)


def mask(text, secrets=None) -> str:
    """Remplace par *** les valeurs secrètes présentes dans un texte."""
    text = str(text)
    for valeur in valeurs_secretes() if secrets is None else secrets:
        text = text.replace(valeur, MASQUE)
    return text


def masquer(donnee, secrets):
    """Comme mask(), dans tous les textes d'une donnée JSON (clés comprises). La donnée d'origine n'est pas modifiée."""
    if isinstance(donnee, str):
        return mask(donnee, secrets)
    if isinstance(donnee, dict):
        return {masquer(k, secrets): masquer(v, secrets) for k, v in donnee.items()}
    if isinstance(donnee, list):
        return [masquer(v, secrets) for v in donnee]
    if isinstance(donnee, (int, float)) and str(donnee) in secrets:
        return MASQUE
    return donnee
