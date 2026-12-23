"""nodes/workflow_node.py — appelle un autre workflow comme une étape.

Step YAML:
    - id: appel
      type: workflow
      path: lecture_mails.yaml        # relatif au dossier du workflow qui l'appelle
      inputs:
        nombre: "{{nombre}}"          # remplace les valeurs du bloc `inputs:` du sous-workflow
    - id: suite
      type: log
      message: "{{appel.output}} / {{appel.steps.compter.output}}"

Le sous-workflow tourne dans le même fil que l'étape qui l'appelle (celui d'une branche, dans une étape parallel), avec les mêmes rappels (événements, validations,
saisies, arrêt, bac à sable) : voir WorkflowEngine.sous_moteur().
"""

from pathlib import Path

from . import register

MAX_PROFONDEUR = 3      # niveaux de sous-workflows sous le workflow principal (décision D6)


def chemin_enfant(path, dossier) -> Path:
    """Chemin absolu d'un sous-workflow ; un chemin relatif part du dossier du workflow parent."""
    return (Path(dossier) / str(path).strip()).resolve()


def refus(chemin: Path, pile) -> str | None:
    """Raison de ne pas ouvrir `chemin`, sinon None. pile : fichiers déjà ouverts, du workflow principal à l'appelant."""
    if chemin in pile:
        return "appel circulaire : " + " → ".join(p.name for p in (*pile, chemin))
    if len(pile) > MAX_PROFONDEUR:
        return (f"profondeur maximale atteinte ({MAX_PROFONDEUR} niveaux de sous-workflows) : "
                + " → ".join(p.name for p in (*pile, chemin)))
    if not chemin.is_file():
        return f"sous-workflow introuvable : {chemin.name} (dossier {chemin.parent})"
    return None


@register("workflow", summary="Exécute un autre workflow comme une étape ; sortie : le message de son étape end.", params={
    "path":   ("fichier du sous-workflow, relatif au dossier du workflow parent (sans {{variable}})", True),
    "inputs": ("valeurs des entrées du sous-workflow : un dictionnaire {nom: valeur}, dont les noms sont déclarés dans "
               "son bloc « inputs »", False),
})
def workflow(params: dict) -> dict:
    """
    Output fields:
        output: message de l'étape `end` du sous-workflow (vide sans étape end), ou son message d'erreur
        steps:  résultats de ses étapes : {{appel.steps.<id>.output}}
    """
    moteur = params["_engine"]                    # moteur du workflow parent, fourni par engine.py
    chemin = chemin_enfant(params.get("path", ""), moteur.path.parent)
    raison = refus(chemin, moteur.pile)
    if raison:
        return {"output": raison, "steps": {}, "status": "error"}
    try:
        enfant = moteur.sous_moteur(chemin, params.get("inputs") or {}, params["_step_id"],
                                    cancel=params.get("_cancel"), emettre=params.get("_emettre"))
    except Exception as exc:                      # YAML invalide, encodage, fichier qui n'est pas un workflow
        premiere_ligne = (str(exc).splitlines() or [type(exc).__name__])[0]
        return {"output": f"sous-workflow illisible : {chemin.name} ({premiere_ligne})", "steps": {}, "status": "error"}
    resultat = enfant.run()
    message = resultat["message"]
    if resultat["status"] == "error" and resultat["step_id"] is None:
        message = f"{chemin.name} : {message}"    # refusé avant sa première étape : le numéro de ligne est le sien
    return {"output": message, "steps": resultat["ctx"],
            "status": "ok" if resultat["status"] == "done" else "error"}
