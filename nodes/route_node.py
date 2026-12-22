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


def composer_question(question: str, choices: dict) -> str:
    """Question suivie des choix, un par ligne ; la demande de JSON est ajoutée ensuite (sortie_structuree.consigne)."""
    lignes = [f"- {choix} : {description}" if description else f"- {choix}" for choix, description in choices.items()]
    return (question.strip() + "\n\nRéponds par l'un de ces choix :\n" + "\n".join(lignes)
            + "\n\nTu dois seulement choisir : ne traite pas la demande, une autre étape s'en charge.")


def _avertir(params: dict, message: str) -> None:
    """Avertissement du workflow (historique et interface), ou ligne dans la console sans interface."""
    if params.get("_callback"):
        etape = str(params["_step_id"]).rsplit("/", 1)[-1]      # le sous-workflow est ajouté par WorkflowEngine._relais
        params["_callback"]({"type": "workflow_warning", "message": f"étape « {etape} » : {message}"})
    else:
        print(f"  ⚠  {message}")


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

    Une réponse qui n'est aucun des choix, même après une relance, mène à la branche par défaut avec un
    avertissement : l'étape n'est pas en erreur.

    Champs produits :
        output, choix : l'id choisi
        raison        : la raison donnée par CSAgent (texte, éventuellement vide)
        thoughts      : tout son raisonnement
    """
    choices = params["choices"]
    result, erreurs = demander_json(params, composer_question(str(params["question"]), choices),
                                    _schema_reponse(list(choices)), attendu="aux choix proposés")
    if result["status"] != "ok":                     # CSAgent injoignable, arrêt demandé… : ce n'est pas une réponse
        return result
    if erreurs:
        defaut = branche_par_defaut(params)
        _avertir(params, f"route : réponse hors liste, branche par défaut « {defaut} » ({' ; '.join(erreurs)})")
        return {"output": defaut, "choix": defaut, "raison": "réponse hors liste, branche par défaut",
                "thoughts": result["thoughts"], "status": "ok"}
    data = result["data"]
    return {"output": data["choix"], "choix": data["choix"], "raison": str(data.get("raison") or "").strip(),
            "thoughts": result["thoughts"], "status": "ok"}
