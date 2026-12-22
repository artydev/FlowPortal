"""
nodes/route_node.py — étape `route` : CSAgent choisit la suite parmi des branches déclarées
───────────────────────────────────────────────────────────────────────────────────────────
Le workflow liste les choix possibles ; chaque choix est l'id d'une étape. CSAgent répond par l'un d'eux et
donne sa raison : il ne peut ni inventer une étape, ni créer un lien.

    - id: aiguillage
      type: route
      question: "Quel traitement pour cette demande ? {{demande}}"
      choices:
        code: "question sur du code source"
        doc: "question sur la documentation"
        humain: "demande ambiguë ou sensible"
      default: humain

L'échange avec CSAgent (connexion, confirmations, relance) est celui de l'étape `agent` avec `output_schema`.
Le moteur suit `choix` (voir WorkflowEngine._next_id).
"""

from . import register
from .agent_node import demander_json


def branche_par_defaut(etape: dict) -> str | None:
    """Étape suivie quand CSAgent n'a pas choisi : `default`, sinon le premier choix déclaré."""
    return etape.get("default") or next(iter(etape.get("choices") or {}), None)


def _schema_reponse(choix: list) -> dict:
    # « raison » n'est ni obligatoire ni typée : un bon choix mal expliqué reste un bon choix
    return {"type": "object", "required": ["choix"],
            "properties": {"choix": {"enum": choix},
                           "raison": {"description": "la raison de ce choix, en une phrase"}}}


@register("route", summary="Demande à CSAgent de choisir l'étape suivante parmi des branches déclarées ; sortie : le choix.", params={
    "question":     ("question posée à CSAgent (accepte les {{variables}})", True),
    "choices":      ("branches possibles : {id d'étape: description}, la description aide CSAgent à choisir", True),
    "default":      ("id de l'étape suivie si CSAgent ne répond pas par l'un des choix (défaut : le premier choix)", False),
    "csagent_url":  ("URL de CSAgent (défaut : comme l'étape agent)", False),
    "csagent_key":  ("clé d'API (défaut demo-secret)", False),
    "timeout":      ("secondes sans donnée avant abandon (défaut 180)", False),
    "auto_confirm": ("true = approuver automatiquement les demandes de confirmation de CSAgent", False),
})
def route(params: dict) -> dict:
    """
    Fait choisir l'étape suivante par CSAgent.

    Champs produits :
        output, choix : l'id choisi
        raison        : la raison donnée par CSAgent (texte, éventuellement vide)
        thoughts      : tout son raisonnement
    """
    choix = list(params["choices"])
    result, erreurs = demander_json(params, str(params["question"]).strip(), _schema_reponse(choix),
                                    attendu="aux choix proposés")
    if erreurs:
        return {"output": "Réponse hors liste : " + " ; ".join(erreurs), "status": "error"}
    if result["status"] != "ok":
        return result
    data = result["data"]
    return {"output": data["choix"], "choix": data["choix"], "raison": str(data.get("raison") or "").strip(),
            "thoughts": result["thoughts"], "status": "ok"}
