"""Lecture d'un formulaire multipart/form-data, pour les faux CSAgent des tests."""


def lire_prompt(handler) -> str:
    """Champ « prompt » de la requête POST /api/chat que reçoit `handler`, exactement comme il a été envoyé."""
    corps = handler.rfile.read(int(handler.headers["Content-Length"]))
    frontiere = handler.headers["Content-Type"].split("boundary=")[1].encode()
    for partie in corps.split(b"--" + frontiere):
        entete, _, valeur = partie.partition(b"\r\n\r\n")
        if b'name="prompt"' in entete:
            return valeur.removesuffix(b"\r\n").decode("utf-8")
    raise AssertionError("champ « prompt » absent du formulaire")
