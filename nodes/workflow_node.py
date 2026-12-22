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

Le sous-workflow tourne dans le même fil que son parent, avec les mêmes rappels (événements, validations,
saisies, arrêt, bac à sable) : voir WorkflowEngine.sous_moteur().
"""

from pathlib import Path

from . import register


def chemin_enfant(path, dossier) -> Path:
    """Chemin absolu d'un sous-workflow ; un chemin relatif part du dossier du workflow parent."""
    return (Path(dossier) / str(path).strip()).resolve()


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
    enfant = moteur.sous_moteur(chemin, params.get("inputs") or {}, params["_step_id"])
    resultat = enfant.run()
    message = resultat["message"]
    if resultat["status"] == "error" and resultat["step_id"] is None:
        message = f"{chemin.name} : {message}"    # refusé avant sa première étape : le numéro de ligne est le sien
    return {"output": message, "steps": resultat["ctx"],
            "status": "ok" if resultat["status"] == "done" else "error"}
