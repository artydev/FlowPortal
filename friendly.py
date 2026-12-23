"""
friendly.py — vocabulaire « langage courant » pour les non-techniciens.

Un seul endroit pour : l'icône et le verbe de chaque type d'étape, le titre lisible d'un workflow,
et la traduction des messages de validation (schema.py, portal.py) en phrases compréhensibles.
Utilisé par assist.py (réponse structurée du chat) et portal.py (cartes).
"""

import re

STEP_KINDS = {
    "agent": ("🤖", "Réfléchit (IA)"), "file_write": ("💾", "Enregistre un fichier"), "file_read": ("📖", "Lit un fichier"),
    "python": ("🧮", "Calcule"), "shell": ("⚙️", "Lance un programme"), "http_get": ("🌐", "Récupère une page web"),
    "http_post": ("📤", "Envoie des données"), "http_put": ("📤", "Envoie des données"),
    "http_delete": ("🗑️", "Supprime à distance"), "human_approval": ("👤", "Vous demande de valider"),
    "user_input": ("✍️", "Vous pose une question"), "mcp_call": ("🔌", "Utilise un outil"),
    "mcp_tools": ("🔌", "Utilise un outil"), "log": ("📄", "Note un message"), "end": ("✅", "Fin"),
    "transform": ("🔄", "Met en forme"), "workflow": ("🧩", "Lance un autre workflow"),
    "route": ("🔀", "Choisit la suite (IA)"), "parallel": ("⏩", "Fait plusieurs choses en même temps"),
}


# Icône d'un workflow selon sa catégorie (cartes de la bibliothèque) ; à défaut, celle de son étape la plus parlante.
CATEGORY_ICONS = {"documents": "📄", "réunions": "📝", "chiffres": "📊", "rédaction": "✉️", "web": "🌐"}


def step_kind(step_type: str) -> dict:
    """{"icon", "kind"} d'un type d'étape ; un type inconnu reste lisible."""
    icon, kind = STEP_KINDS.get(step_type, ("▫️", "Étape"))
    return {"icon": icon, "kind": kind}


def friendly_title(name: str) -> str:
    """« sales-report_pipeline » → « Sales report pipeline »."""
    text = re.sub(r"[-_]+", " ", str(name or "")).strip()
    return text[:1].upper() + text[1:]


_PARAMS = {"path": "le fichier", "prompt": "la consigne", "url": "l'adresse", "content": "le contenu",
           "command": "la commande", "message": "le message", "code": "le code", "tool": "l'outil", "server": "le serveur",
           "question": "la question", "choices": "la liste des choix"}

# (motif du message technique, phrase ; {param} est remplacé) — la phrase est préfixée par « titre : ».
# Une phrase vide signifie « ne pas montrer » (avertissement sans intérêt pour un non-technicien).
_RULES = [
    (r"pas d'« id »", ""),
    (r"branche .* interdit", "une des actions faites en même temps doit devenir une étape à part (question, validation, choix par l'IA…)."),
    (r": branche |« branches »|max_workers", "la liste des actions à faire en même temps est à compléter ou à corriger."),
    (r"paramètre obligatoire « ?(\w+) ?» manquant", "il manque {param} pour que cette étape fonctionne."),
    (r"sous-workflow|appel circulaire", "cette étape appelle un autre workflow qui est absent, en erreur, ou qui l'appelle lui-même."),
    (r"« inputs » doit|l'entrée « .* n'est pas déclarée", "une valeur transmise à l'autre workflow n'est pas reconnue."),
    (r"variable d'état|set, variable|« set » doit|« state »", "une valeur que le workflow garde en mémoire est mal décrite ou n'existe pas."),
    (r"id en double", "cette étape porte le même nom interne qu'une autre : l'assistant doit en renommer une."),
    (r"« type » manquant|type « .* inconnu", "cette étape utilise une action qui n'existe pas."),
    (r"clé « .* inconnue", "un réglage de cette étape n'est pas reconnu, il sera ignoré."),
    (r"ne désigne aucune étape", "cette étape renvoie vers une étape qui n'existe pas."),
    (r"« default » absent", "dites quelle étape suivre quand l'IA ne sait pas choisir ; sinon ce sera la première de la liste."),
    (r"sans effet sur une étape route", "un réglage de cette étape ne sert à rien : c'est l'IA qui choisit la suite."),
    (r"« choices »", "la liste des choix proposés à l'IA est à compléter ou à corriger."),
    (r"« question » doit", "écrivez la question à poser à l'IA."),
    (r"output_schema", "le format de réponse attendu de l'IA est mal décrit dans cette étape."),
    (r"cycle sans limite", "cette étape peut se répéter un très grand nombre de fois : fixez un nombre maximal de répétitions."),
    (r"max_visits", "le nombre maximal de répétitions de cette étape est mal réglé."),
    (r"on_\w+.* absent|absent, le workflow s'arrêtera", "dites ce qui se passe ensuite (si vous acceptez ou refusez), sinon le déroulement s'arrête ici."),
    (r"ne correspond à aucune étape ni entrée", "cette étape utilise un résultat qui n'existe pas, elle recevra du vide."),
    (r"à la racine", "cette étape enregistre un fichier au mauvais endroit : il doit aller dans le dossier des résultats."),
]


def friendly_problem(message: str, title: str = "") -> str | None:
    """Phrase lisible pour un message de validation ; None s'il n'y a rien à montrer ; repli générique sinon."""
    message = str(message or "")
    prefix = f"« {title} » : " if title else ""
    for pattern, sentence in _RULES:
        match = re.search(pattern, message)
        if not match:
            continue
        if not sentence:
            return None
        param = _PARAMS.get(match.group(1), "une information") if match.groups() else ""
        return prefix + sentence.format(param=param)
    if message.startswith("YAML invalide"):
        return "Le fichier est mal écrit. Demandez à l'assistant de le corriger."
    if "« steps »" in message:
        return "Le workflow n'a aucune étape."
    return prefix + "cette étape est à revoir. Demandez à l'assistant de la corriger."


# ── échecs d'exécution : une phrase claire à la place du message technique ───────────────────────────────────────────
# Agent d'une branche parallel (agents_dedies.py) : le CSAgent principal du portail, lui, peut très bien fonctionner.
_AGENT_DEDIE = re.compile(r"CSAgent (est introuvable|n'a pas pu être (lancé|vérifié)|s'est arrêté (au démarrage|pendant la question)|"
                          r"ne répond pas après)")
_AGENT_DOWN = re.compile(r"10061|errno 111|connection refused|cannot reach csagent|expressément refusée|actively refused", re.I)


def explain_failure(text) -> dict | None:
    """Reconnaît les échecs courants et rend {kind, message, fixable} ; None si le message est inconnu.
    `fixable` : False quand modifier le workflow ne changerait rien (CSAgent arrêté, saisie annulée…)."""
    raw = str(text or "")
    if "CSAgent est trop ancien" in raw:
        return {"kind": "agent_dedie", "fixable": False,
                "message": "CSAgent est trop ancien pour faire travailler plusieurs agents en même temps : installez la version "
                           "0.9.24 ou une plus récente."}
    if _AGENT_DEDIE.search(raw):
        return {"kind": "agent_dedie", "fixable": False,
                "message": "Un des agents n'a pas pu démarrer ou s'est arrêté en route. Vérifiez que CSAgent est bien installé, "
                           "puis réessayez."}
    if _AGENT_DOWN.search(raw):
        return {"kind": "agent_down", "fixable": False,
                "message": "CSAgent ne répond pas. Vérifiez qu'il est démarré (start_agent), puis réessayez."}
    if raw.startswith("Saisie annulée"):
        return {"kind": "input_cancelled", "fixable": False, "message": "La saisie a été annulée."}
    if raw.startswith("Saisie vide"):
        return {"kind": "input_empty", "fixable": False, "message": "Un texte était obligatoire, mais la saisie était vide."}
    return None
