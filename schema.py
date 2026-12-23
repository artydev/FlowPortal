"""
schema.py — le vocabulaire du YAML CSFlow, en un seul endroit
──────────────────────────────────────────────────────────────
Les mots-clés propres à chaque type d'étape sont déclarés dans le décorateur
@register(..., params={...}) de chaque nœud (dossier nodes/). Ce module y ajoute
les mots-clés communs aux étapes et le type `end` (géré par le moteur), puis offre :

    check(texte_yaml)       → liste de (niveau, ligne, message) : erreurs et avertissements
    check_file(chemin)      → la même chose, en ouvrant aussi les sous-workflows (étapes `workflow`)
    describe(markdown)      → l'aide listant tous les types et leurs paramètres
    json_schema()           → un schéma JSON (autocomplétion et erreurs dans VS Code)

En ligne de commande (depuis workflow\\) :
    python engine.py --nodes             liste les types d'étape et leurs paramètres
    python engine.py --check f.yaml      valide un ou plusieurs workflows
    python engine.py --schema            écrit le schéma JSON sur la sortie standard
"""

import difflib
import re
from pathlib import Path

import yaml

import etat
import jsonlogic
import sortie_structuree
from nodes import PARAMS, REGISTRY, SUMMARIES
from nodes.parallel_node import MAX_AGENTS, NOMS_RESERVES, TYPES_EXCLUSIFS_SOUS_WORKFLOW, TYPES_INTERDITS, etapes_des_branches
from nodes.workflow_node import chemin_enfant, refus

# ── mots-clés du fichier ──────────────────────────────────────────────────────
TOP_KEYS = {
    "name":        "nom du workflow (affiché dans l'interface)",
    "description": "description du workflow",
    "category":    "catégorie du workflow (texte libre) : sert à filtrer et regrouper les cartes du portail",
    "inputs":      "variables d'entrée, utilisables dans tout le workflow avec {{nom}}",
    "state":       "variables d'état, qui gardent leur valeur d'un passage de boucle à l'autre : "
                   "{nom: {type, reduce, default}} ; mises à jour par « set » sur une étape, lues avec {{state.nom}}",
    "steps":       "liste des étapes",
}

# Mots-clés acceptés sur TOUTE étape (lus par le moteur, pas par les nœuds)
COMMON_KEYS = {
    "id":                ("identifiant unique de l'étape ; son résultat s'utilise avec {{id.output}}", True),
    "type":              ("type d'étape (liste : python engine.py --nodes)", True),
    "description":       ("libellé affiché dans l'interface", False),
    "skip_if":           ("expression Python ; si elle est vraie, l'étape est ignorée. "
                          "Ex : \"'{{statut.output}}' != 'ROUGE'\"", False),
    "skip_if_logic":     ("règle JsonLogic (jsonlogic.com) ; si elle est vraie, l'étape est ignorée. "
                          "Les données sont les résultats des étapes. "
                          "Ex : {\"!=\": [{\"var\": \"statut.output\"}, \"ROUGE\"]}", False),
    "next_if":           ("routage JsonLogic : liste de branches {when: <règle>, goto: <id>}, la première "
                          "vraie gagne ; une branche sans « when » est la branche par défaut ; "
                          "aucune ne convient -> « next » ou l'étape suivante de la liste", False),
    "continue_on_error": ("true = le workflow continue même si l'étape échoue", False),
    "next":              ("id de l'étape suivante (défaut : l'étape suivante dans la liste)", False),
    "max_visits":        ("nombre maximal de passages sur l'étape (entier ≥ 1), pour borner une boucle ; au passage "
                          "de trop, l'étape n'est pas exécutée : le workflow va à « on_max_visits », sinon il "
                          "s'arrête en erreur. Le nombre de passages se lit avec {{id.visits}}", False),
    "on_max_visits":     ("id de l'étape où aller quand « max_visits » est atteint (au lieu d'arrêter "
                          "le workflow en erreur)", False),
    "set":               ("variables d'état à mettre à jour après l'étape : {nom: valeur}, noms déclarés dans « state » ; "
                          "une valeur peut contenir des {{variables}} ou être une règle JsonLogic", False),
    "on_approve":        ("human_approval : id de l'étape suivante si approuvé", False),
    "on_reject":         ("human_approval : id de l'étape suivante si rejeté", False),
}

# Type géré directement par le moteur (engine.py)
END_TYPE = ("end", {"message": ("message affiché à la fin du workflow", False)},
            "Termine le workflow (étape finale, aucune étape ne peut la suivre).")

BUILTIN_VARS = {
    "{{today}}":    "date du jour (AAAA-MM-JJ)",
    "{{now}}":      "date et heure (AAAA-MM-JJTHH:MM:SS)",
    "{{run_id}}":   "identifiant unique du run nom_AAAA-MM-JJ_HH-MM-SS_xxxxxx, stable pour toute l'exécution",
    "{{env.NOM}}":  "variable d'environnement NOM",
    "{{id.output}}": "résultat de l'étape « id » ; autres champs : {{id.returncode}}, {{id.stdout}}, "
                     "{{id.status}}... selon le type",
    "{{state.nom}}": "variable d'état déclarée dans `state`",
    "{{nom}}":      "variable déclarée dans `inputs`",
}

# Types JSON pour le schéma (les autres paramètres acceptent n'importe quelle valeur)
_JSON_TYPES = {
    "timeout":           ["integer", "string"],
    "auto_confirm":      ["boolean", "string"],
    "continue_on_error": ["boolean", "string"],
    "headers":           "object",
    "arguments":         ["object", "string"],
    "max_chars":         ["integer", "string"],
    "max_visits":        "integer",
    "output_schema":     "object",
    "inputs":            "object",
    "set":               "object",
    "choices":           "object",
    "branches":          "object",
    "max_workers":       "integer",
}

# Types d'étape qui interrogent CSAgent : coût, boucles à borner, étiquette « CSAgent » du portail
TYPES_CSAGENT = ("agent", "route")
# Connexion choisie par FlowPortal dans une branche parallel, qui a son propre CSAgent
_CLES_CSAGENT = ("csagent_url", "csagent_key")

_VAR_RE = re.compile(r"\{\{(.+?)\}\}")      # même motif que le moteur


# ── types disponibles ─────────────────────────────────────────────────────────
def _summary(fn) -> str:
    for line in (fn.__doc__ or "").strip().splitlines():
        if line.strip():
            return line.strip()
    return ""


def node_types() -> dict:
    """{type: (params, résumé)} pour tous les types, `end` compris."""
    types = {name: (PARAMS.get(name, {}), SUMMARIES.get(name) or _summary(fn)) for name, fn in REGISTRY.items()}
    types[END_TYPE[0]] = (END_TYPE[1], END_TYPE[2])
    return dict(sorted(types.items()))


def allowed_keys(step_type: str) -> dict:
    keys = {k: d for k, (d, _) in COMMON_KEYS.items()}
    keys.update({k: d for k, (d, _) in node_types().get(step_type, ({}, ""))[0].items()})
    return keys


# ── graphe des étapes ─────────────────────────────────────────────────────────
def aretes(steps: list) -> list:
    """Arêtes du graphe d'un workflow : [{"from", "to", "kind", "label"}], dans l'ordre du YAML.

    label : texte à afficher sur l'arête (règle résumée, « sinon », « approuvé »…), vide si la suite est simple.
    kind : next | sequence (étape suivante de la liste) | condition (branche de next_if) |
    approve | reject | route (choix d'une étape route) | max_visits (sortie on_max_visits). Suit les règles de WorkflowEngine._next_id ;
    une cible inexistante est ignorée (check() la signale)."""
    steps = [s for s in steps if isinstance(s, dict)]
    ids = [s.get("id") for s in steps]
    out = []

    def add(source, target, kind, label=""):
        if source and target and target in ids:
            out.append({"from": source, "to": target, "kind": kind, "label": label})

    for i, step in enumerate(steps):
        sid, stype = step.get("id"), step.get("type")
        if "max_visits" in step:
            add(sid, step.get("on_max_visits"), "max_visits", f"max {step['max_visits']} atteint")
        if stype == "end":
            continue
        if stype == "human_approval":
            add(sid, step.get("on_approve"), "approve", "approuvé")
            add(sid, step.get("on_reject"), "reject", "refusé")
            continue
        if stype == "route":
            choices = step.get("choices")
            choices = choices if isinstance(choices, dict) else {}
            for choix, description in choices.items():
                add(sid, choix, "route", "" if description is None else str(description))
            if step.get("default") not in list(choices):
                add(sid, step.get("default"), "route", "par défaut")
            continue
        branches = step.get("next_if")
        branches = [b for b in branches if isinstance(b, dict)] if isinstance(branches, list) else []
        for branch in branches:
            add(sid, branch.get("goto"), "condition",
                jsonlogic.resume(branch["when"]) if "when" in branch else "sinon")
            if "when" not in branch:             # branche par défaut : la suite n'est jamais atteinte
                break
        else:                                    # aucune branche ne convient : next, sinon l'ordre du fichier
            label = "sinon" if branches else ""
            if "next" in step:
                add(sid, step["next"], "next", label)
            elif i + 1 < len(steps):
                add(sid, ids[i + 1], "sequence", label)
    return out


def cycles(steps: list, edges: list | None = None) -> list:
    """Boucles du graphe : [[id, ...]], chaque boucle étant un groupe d'étapes qui peuvent toutes
    revenir les unes aux autres (composante fortement connexe), dans l'ordre du YAML."""
    edges = aretes(steps) if edges is None else edges
    suivants = {}
    for e in edges:
        suivants.setdefault(e["from"], set()).add(e["to"])
    atteint = {}
    for source in suivants:
        vus, pile = set(), [source]
        while pile:
            for cible in suivants.get(pile.pop(), ()):
                if cible not in vus:
                    vus.add(cible)
                    pile.append(cible)
        atteint[source] = vus
    ids = list(dict.fromkeys(s.get("id") for s in steps if isinstance(s, dict)))
    out, classes = [], set()
    for sid in ids:
        if sid in classes or sid not in atteint.get(sid, ()):
            continue
        groupe = [t for t in ids if t in atteint[sid] and sid in atteint.get(t, ())]
        classes.update(groupe)
        out.append(groupe)
    return out


def cycles_sans_limite(steps: list) -> list:
    """Boucles qu'aucun max_visits n'arrête. Une étape bornée finit par ne plus laisser passer que vers
    on_max_visits : on ne garde d'elle que cette arête, et les boucles qui restent sont sans limite."""
    bornees = {s.get("id") for s in steps if isinstance(s, dict) and "max_visits" in s}
    return cycles(steps, [e for e in aretes(steps) if e["from"] not in bornees or e["kind"] == "max_visits"])


# ── validation ────────────────────────────────────────────────────────────────
def _positions(root) -> dict:
    """Numéros de ligne (à partir de 1) des clés du fichier et de chaque étape."""
    pos = {"top": {}, "state": {}, "steps": []}
    if not isinstance(root, yaml.MappingNode):
        return pos
    for knode, vnode in root.value:
        pos["top"][knode.value] = knode.start_mark.line + 1
        if knode.value == "state" and isinstance(vnode, yaml.MappingNode):
            pos["state"] = {k.value: k.start_mark.line + 1 for k, _ in vnode.value}
        if knode.value == "steps" and isinstance(vnode, yaml.SequenceNode):
            for item in vnode.value:
                d = {"_start": item.start_mark.line + 1}
                if isinstance(item, yaml.MappingNode):
                    d.update({k.value: k.start_mark.line + 1 for k, _ in item.value})
                    d["_branches"] = {b.value: b.start_mark.line + 1 for k, v in item.value
                                      if k.value == "branches" and isinstance(v, yaml.MappingNode) for b, _ in v.value}
                pos["steps"].append(d)
    return pos


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


def _lectures_etat(step: dict) -> list:
    """Variables d'état lues par une étape, sans le préfixe « state. », dans ses {{gabarits}} et ses règles JsonLogic."""
    chemins = [ref.strip() for texte in _strings(step) for ref in _VAR_RE.findall(texte)]
    affectations = step.get("set")
    chemins += jsonlogic.variables([step.get("skip_if_logic"), step.get("next_if"),
                                    [v for v in (affectations.values() if isinstance(affectations, dict) else ())
                                     if jsonlogic.est_regle(v)]])
    return list(dict.fromkeys(c.partition(".")[2] for c in chemins if c.split(".")[0] == "state"))


def _suggest(word, choices) -> str:
    close = difflib.get_close_matches(str(word), [str(x) for x in choices], n=1, cutoff=0.6)
    return f" — vouliez-vous dire « {close[0]} » ?" if close else ""


def _verifier_route(step: dict, ids: list) -> list:
    """Problèmes propres à une étape `route` : [(niveau, clé concernée, message)]."""
    out = []
    question, choices = step.get("question"), step.get("choices")
    if "question" in step and not (isinstance(question, str) and question.strip()):
        out.append(("error", "question", "« question » doit être un texte non vide"))
    if "choices" in step and not (isinstance(choices, dict) and choices):
        out.append(("error", "choices", "« choices » doit être un dictionnaire non vide {id d'étape: description}"))
    for choix, description in (choices if isinstance(choices, dict) else {}).items():
        if not isinstance(choix, str):
            out.append(("error", "choices", f"« choices » : le choix « {choix} » doit être un texte (entre guillemets)"))
        elif choix not in ids:
            out.append(("error", "choices",
                        f"« choices » : « {choix} » ne désigne aucune étape{_suggest(choix, ids)}"))
        if isinstance(description, (dict, list)):
            out.append(("error", "choices", f"« choices » : la description de « {choix} » doit être un texte"))
        elif not str("" if description is None else description).strip():
            out.append(("warn", "choices",
                        f"« choices » : « {choix} » n'a pas de description, CSAgent ne choisira que d'après ce nom"))
    if "default" in step:
        if step["default"] not in ids:
            out.append(("error", "default", f"« default: {step['default']} » ne désigne aucune étape"
                                            f"{_suggest(step['default'], ids)}"))
    elif isinstance(choices, dict) and choices:
        out.append(("warn", "choices", f"« default » absent : si CSAgent ne répond pas par l'un des choix, le premier "
                                       f"(« {next(iter(choices))} ») sera suivi"))
    for key in ("next", "next_if", "on_approve", "on_reject"):
        if key in step:
            out.append(("warn", key, f"« {key} » est sans effet sur une étape route : la suite est l'un des « choices »"))
    return out


def _verifier_workflow(step: dict) -> list:
    """Problèmes de `path` et `inputs` d'une étape `workflow`, sans ouvrir le fichier : [(niveau, clé, message)]."""
    out = []
    if "path" in step and not (isinstance(step["path"], str) and step["path"].strip()):
        out.append(("error", "path", "« path » doit être un nom de fichier (texte)"))
    if "{{" in str(step.get("path", "")):
        out.append(("error", "path", "« path » d'un sous-workflow ne peut pas contenir de {{variable}} : le fichier appelé "
                                     "doit être connu avant l'exécution (utilisez next_if pour choisir entre plusieurs étapes)"))
    if not isinstance(step.get("inputs"), (dict, type(None))):
        out.append(("error", "inputs", "« inputs » doit être un dictionnaire {nom: valeur}"))
    return out


def _verifier_parallel(step: dict, types: dict) -> list:
    """Problèmes propres à une étape `parallel` : [(niveau, nom de la branche ou clé, message)]."""
    out = []
    limite, branches = step.get("max_workers", 1), step.get("branches")
    if not isinstance(limite, int) or isinstance(limite, bool) or limite < 1:
        out.append(("error", "max_workers", f"« max_workers: {limite} » doit être un entier supérieur ou égal à 1"))
    if "branches" in step and not (isinstance(branches, dict) and branches):
        out.append(("error", "branches", "« branches » doit être un dictionnaire non vide {nom: {type: …}}"))
    for nom, branche in (branches if isinstance(branches, dict) else {}).items():
        def add(level, msg):
            out.append((level, str(nom), f"branche {nom} : {msg}"))

        if not isinstance(nom, str) or not etat.nom_valide(nom):
            add("error", "le nom doit commencer par une lettre et ne contenir que lettres, chiffres, _ et - "
                         "(entre guillemets si YAML le lit autrement, comme on ou yes)")
        elif nom in NOMS_RESERVES:
            add("error", f"nom réservé ({', '.join(NOMS_RESERVES)}), renommez-la")
        stype = branche.get("type") if isinstance(branche, dict) else None
        if not stype:
            add("error", "attendu {type: …, paramètres de ce type}")
            continue
        if stype in TYPES_INTERDITS:
            add("error", f"type {stype} interdit dans une étape parallel ; faites-en une étape à part")
            continue
        if stype not in types:
            permis = [t for t in types if t not in TYPES_INTERDITS]
            add("error", f"type « {stype} » inconnu{_suggest(stype, permis)} (types : {', '.join(permis)})")
            continue
        params = types[stype][0]
        for cle in branche:
            if cle in params or cle in ("type", "description"):
                continue
            if cle in COMMON_KEYS:                # ignorée, elle ferait croire à une condition ou à une suite
                add("error", f"« {cle} » n'est pas possible dans une branche, seulement sur l'étape parallel")
            else:
                add("warn", f"clé « {cle} » inconnue, elle sera ignorée{_suggest(cle, params)}")
        for cle, (_, requis) in params.items():
            if requis and cle not in branche:
                add("error", f"paramètre obligatoire « {cle} » manquant")
        if stype == "workflow":
            for level, _, msg in _verifier_workflow(branche):
                add(level, msg)
        if stype == "agent":
            for cle in _CLES_CSAGENT:
                if cle in branche:
                    add("error", f"« {cle} » n'est pas possible dans une branche : elle a son propre CSAgent, en lecture seule")
            if "auto_confirm" in branche:
                add("warn", "« auto_confirm » est sans effet dans une branche : l'agent y est en lecture seule")
            if "output_schema" in branche:
                for level, msg in sortie_structuree.verifier_schema(branche["output_schema"]):
                    add(level, msg)
        for ref in dict.fromkeys(r.strip() for texte in _strings(branche) for r in _VAR_RE.findall(texte)):
            if ref.split(".")[0] == step.get("id") and ref.split(".")[1:2] and ref.split(".")[1] in branches:
                add("warn", f"« {{{{{ref}}}}} » : une branche ne voit pas le résultat des autres, elles s'exécutent en "
                            f"même temps ; lisez-le dans une étape suivante")
    agents = sum(b["type"] == "agent" for b in etapes_des_branches(step) if "type" in b)
    if isinstance(limite, int) and limite > MAX_AGENTS and agents > MAX_AGENTS:
        out.append(("warn", "max_workers", f"« max_workers: {limite} » : {MAX_AGENTS} agents au plus travaillent en même temps, "
                                           f"les autres attendent leur tour"))
    return out


def check(text: str) -> list:
    """Valide un workflow. Retourne [(niveau, ligne|None, message)], niveau = 'error' | 'warn'."""
    issues = []

    def add(level, line, msg):
        issues.append((level, line, msg))

    try:
        wf = yaml.safe_load(text)
        root = yaml.compose(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        return [("error", mark.line + 1 if mark else None, f"YAML invalide : {exc}")]

    if not isinstance(wf, dict):
        return [("error", 1, "le fichier doit être un dictionnaire YAML avec une clé « steps »")]

    pos = _positions(root)

    for key in wf:
        if key not in TOP_KEYS:
            add("warn", pos["top"].get(key),
                f"clé « {key} » inconnue au niveau du workflow{_suggest(key, TOP_KEYS)} "
                f"(clés : {', '.join(TOP_KEYS)})")

    if "category" in wf and not isinstance(wf["category"], (str, type(None))):
        add("error", pos["top"].get("category"), "« category » doit être un texte (ex. category: Démo)")

    declarations, declarees = wf.get("state") or {}, {}          # declarees : celles sans erreur
    if not isinstance(declarations, dict):
        add("error", pos["top"].get("state"), "« state » doit être un dictionnaire {nom: {type, reduce, default}}")
        declarations = {}
    for nom, decl in declarations.items():
        problemes = etat.verifier_declaration(nom, decl)
        for level, msg in problemes:
            add(level, pos["state"].get(str(nom), pos["top"].get("state")), msg)
        if not any(level == "error" for level, _ in problemes):
            declarees[nom] = decl
    if declarations and "state" in (wf.get("inputs") or {}):
        add("error", pos["top"].get("inputs"),
            "l'entrée « state » porte le nom réservé aux variables d'état ; renommez-la")

    steps = wf.get("steps")
    if not isinstance(steps, list) or not steps:
        add("error", pos["top"].get("steps", 1), "« steps » doit être une liste d'étapes non vide")
        return issues

    types = node_types()
    ids = [s.get("id") for s in steps if isinstance(s, dict) and s.get("id")]
    known_refs = set(ids) | set(wf.get("inputs") or {}) | {"today", "now", "run_id"}
    if declarations:
        known_refs.add("state")
    seen = set()

    for i, step in enumerate(steps):
        sp = pos["steps"][i] if i < len(pos["steps"]) else {}
        start = sp.get("_start")
        if not isinstance(step, dict):
            add("error", start, f"étape n°{i + 1} : chaque étape doit être un dictionnaire")
            continue

        sid = step.get("id")
        label = f"étape « {sid} »" if sid else f"étape n°{i + 1}"
        if not sid:
            add("warn", start, f"{label} : pas d'« id » (le moteur utilisera step_{i + 1})")
        elif sid in seen:
            add("error", sp.get("id", start), f"{label} : id en double")
        elif sid == "state" and wf.get("state"):
            add("error", sp.get("id", start),
                f"{label} : l'id « state » est réservé aux variables d'état, qu'elle écraserait ; renommez l'étape")
        seen.add(sid)

        stype = step.get("type")
        if not stype:
            add("error", start, f"{label} : « type » manquant")
            continue
        if stype not in types:
            add("error", sp.get("type", start),
                f"{label} : type « {stype} » inconnu{_suggest(stype, types)} "
                f"(types : {', '.join(types)})")
            continue

        params = types[stype][0]
        allowed = allowed_keys(stype)
        for key in step:
            if key not in allowed:
                add("warn", sp.get(key, start),
                    f"{label} ({stype}) : clé « {key} » inconnue, elle sera ignorée"
                    f"{_suggest(key, allowed)}")
        for key, (_, required) in params.items():
            if required and key not in step:
                add("error", start, f"{label} ({stype}) : paramètre obligatoire « {key} » manquant")

        for key in ("next", "on_approve", "on_reject", "on_max_visits"):
            if key in step and step[key] not in ids:
                add("error", sp.get(key, start),
                    f"{label} : « {key}: {step[key]} » ne désigne aucune étape{_suggest(step[key], ids)}")
        if "max_visits" in step:
            limit = step["max_visits"]
            if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
                add("error", sp.get("max_visits", start),
                    f"{label} : « max_visits: {limit} » doit être un entier supérieur ou égal à 1")
        if "on_max_visits" in step:
            if "max_visits" not in step:
                add("warn", sp.get("on_max_visits", start),
                    f"{label} : « on_max_visits » sans « max_visits » : cette sortie ne sera jamais utilisée")
            if sid and step["on_max_visits"] == sid:
                add("error", sp.get("on_max_visits", start),
                    f"{label} : « on_max_visits » ne peut pas désigner l'étape elle-même")
        if "output_schema" in params and "output_schema" in step:
            for level, msg in sortie_structuree.verifier_schema(step["output_schema"]):
                add(level, sp.get("output_schema", start), f"{label} : {msg}")
        if stype == "route":
            for level, key, msg in _verifier_route(step, ids):
                add(level, sp.get(key, start), f"{label} : {msg}")
        if stype == "parallel":
            for level, cle, msg in _verifier_parallel(step, types):
                add(level, sp.get("_branches", {}).get(cle, sp.get(cle, start)), f"{label} : {msg}")
        if stype == "workflow":
            for level, key, msg in _verifier_workflow(step):
                add(level, sp.get(key, start), f"{label} : {msg}")
        affectations = step.get("set")
        if not isinstance(affectations, (dict, type(None))):
            add("error", sp.get("set", start), f"{label} : « set » doit être un dictionnaire {{nom: valeur}}")
            affectations = None
        for nom, valeur in (affectations or {}).items():
            if nom not in declarations:
                add("error", sp.get("set", start),
                    f"{label} : set, variable « {nom} » non déclarée dans « state »{_suggest(nom, declarations)}")
            elif nom in declarees:
                for level, msg in etat.verifier_valeur(nom, valeur, declarees[nom]):
                    add(level, sp.get("set", start), f"{label} : {msg}")
        nif = step.get("next_if")
        if nif is not None:
            if not isinstance(nif, list):
                add("error", sp.get("next_if", start),
                    f"{label} : « next_if » doit être une liste de branches {{when, goto}}")
            else:
                for n, br in enumerate(nif, 1):
                    if not isinstance(br, dict) or "goto" not in br or set(br) - {"when", "goto"}:
                        add("error", sp.get("next_if", start),
                            f"{label} : next_if, branche {n} : attendu {{when: <règle>, goto: <id>}}")
                    elif not isinstance(br["goto"], str) or br["goto"] not in ids:
                        add("error", sp.get("next_if", start),
                            f"{label} : next_if, branche {n} : « goto: {br['goto']} » ne désigne aucune étape"
                            f"{_suggest(br['goto'], ids)}")
                    elif "when" not in br and n != len(nif):
                        add("warn", sp.get("next_if", start),
                            f"{label} : next_if, branche {n} sans « when » : les suivantes ne seront jamais atteintes")
        if stype == "human_approval":
            for key in ("on_approve", "on_reject"):
                if key not in step:
                    add("warn", start, f"{label} : « {key} » absent, le workflow s'arrêtera sur cette branche")

        if declarations:
            for chemin in _lectures_etat(step):
                if not chemin:
                    add("warn", start, f"{label} : « state » seul ne donne rien, précisez la variable d'état : "
                                       f"{{{{state.nom}}}}")
                elif chemin.split(".")[0] not in declarations:
                    add("warn", start, f"{label} : la variable d'état « {chemin} » n'est pas déclarée dans « state » "
                                       f"(sera remplacée par du vide){_suggest(chemin, declarations)}")

        for text_value in _strings({k: v for k, v in step.items() if k != "id"}):
            for ref in _VAR_RE.findall(text_value):
                head = ref.strip().split(".", 1)[0]
                if ref.strip().startswith("env.") or head in known_refs:
                    continue
                add("warn", start,
                    f"{label} : « {{{{{ref.strip()}}}}} » ne correspond à aucune étape ni entrée "
                    f"(sera remplacé par du vide){_suggest(head, known_refs)}")

    if not any(level == "error" for level, _, _ in issues):      # graphe fiable seulement sans erreur
        for boucle in cycles_sans_limite(steps):
            for i, step in enumerate(steps):
                if step.get("id") in boucle and "max_visits" not in step and \
                        any(s.get("type") in TYPES_CSAGENT for s in (step, *etapes_des_branches(step))):
                    add("warn", pos["steps"][i].get("_start"),
                        f"étape « {step['id']} » ({step['type']}) : dans un cycle sans limite ({', '.join(boucle)}), "
                        f"CSAgent peut être appelé des centaines de fois ; ajoutez « max_visits »")

    issues.sort(key=lambda x: (x[1] is None, x[1] or 0))
    return issues


# ── sous-workflows (étapes `workflow`) ────────────────────────────────────────
def _lire_workflow(chemin: Path) -> tuple:
    """(texte, workflow) d'un fichier ; (None, {}) s'il est illisible ou n'est pas un workflow."""
    try:
        text = chemin.read_text(encoding="utf-8")
        wf = yaml.safe_load(text)
    except (OSError, ValueError, yaml.YAMLError):
        return None, {}
    return (text, wf) if isinstance(wf, dict) and isinstance(wf.get("steps"), list) else (None, {})


def _appels(wf: dict) -> list:
    """[(position, branche, étape)] des appels de sous-workflow dont le fichier est connu (check() signale les autres).
    branche : nom de la branche qui appelle, None pour une étape `workflow`."""
    steps = wf.get("steps")
    return [(i, nom, s) for i, step in enumerate(steps if isinstance(steps, list) else []) if isinstance(step, dict)
            for nom, s in [(None, step), *((b["id"], b) for b in etapes_des_branches(step))]
            if s.get("type") == "workflow" and isinstance(s.get("path"), str) and s["path"].strip() and "{{" not in s["path"]]


def refus_branche(branche: dict, dossier) -> str | None:
    """Raison pour laquelle le sous-workflow d'une branche parallel ne peut pas y tourner, sinon None."""
    if branche.get("type") != "workflow":
        return None
    for s in etapes_incluses({"steps": [branche]}, dossier):
        if s.get("type") in TYPES_EXCLUSIFS_SOUS_WORKFLOW:
            return (f"{Path(str(branche.get('path'))).name} contient une étape {s['type']} (« {s.get('id')} »), interdite dans "
                    f"une étape parallel ; appelez-le dans une étape à part")
    return None


def etapes_incluses(wf: dict, dossier) -> list:
    """Étapes d'un workflow et de tous les sous-workflows qu'il peut appeler, branches des étapes parallel comprises.
    dossier : celui du workflow.
    Un fichier appelé plusieurs fois n'est compté qu'une fois ; un fichier absent ou illisible est ignoré."""
    out, vus, pile = [], set(), [(wf, Path(dossier))]
    while pile:
        courant, base = pile.pop(0)
        steps = courant.get("steps")
        for s in steps if isinstance(steps, list) else []:
            if isinstance(s, dict):
                out += [s, *etapes_des_branches(s)]
        for _, _, step in _appels(courant):
            chemin = chemin_enfant(step["path"], base)
            if chemin not in vus:
                vus.add(chemin)
                pile.append((_lire_workflow(chemin)[1], chemin.parent))
    return out


def _probleme(chemin: Path, pile: tuple, connus: dict) -> str | None:
    """Première raison pour laquelle le sous-workflow `chemin`, appelé depuis `pile`, échouerait à coup sûr."""
    if (chemin, pile) not in connus:
        connus[chemin, pile] = _chercher_probleme(chemin, pile, connus)
    return connus[chemin, pile]


def _chercher_probleme(chemin: Path, pile: tuple, connus: dict) -> str | None:
    raison = refus(chemin, pile)
    if raison:
        return raison
    text, wf = _lire_workflow(chemin)
    if text is None:
        return f"sous-workflow illisible : {chemin.name}"
    for level, line, msg in check(text):
        if level == "error":
            return f"erreur dans le sous-workflow {chemin.name}{f', ligne {line}' if line else ''} : {msg}"
    for _, branche, step in _appels(wf):
        raison = _probleme(chemin_enfant(step["path"], chemin.parent), (*pile, chemin), connus) \
            or (refus_branche(step, chemin.parent) if branche else None)
        if raison:
            return raison
    return None


def check_sous_workflows(text: str, dossier, fichier=None) -> list:
    """Contrôle les sous-workflows appelés par un workflow, en ouvrant leurs fichiers. Même résultat que check().

    dossier : dossier du workflow ; fichier : son chemin s'il est connu (pour repérer qu'il s'appelle lui-même).
    Erreurs : fichier absent ou illisible, appel circulaire, trop de niveaux, erreur dans un sous-workflow.
    Avertissements : entrée inconnue du sous-workflow, sous-workflow avec agent dans une boucle sans limite."""
    try:
        wf = yaml.safe_load(text)
        pos = _positions(yaml.compose(text))["steps"]
    except yaml.YAMLError:
        return []                                 # déjà signalé par check()
    if not isinstance(wf, dict):
        return []
    dossier = Path(dossier)
    # sans chemin connu, un nom fictif tient la place du workflow principal dans la pile (compte des niveaux)
    pile = (Path(fichier).resolve() if fichier else dossier.resolve() / "(ce workflow)",)
    issues, connus = [], {}
    appels = _appels(wf)
    sans_limite = {sid for boucle in cycles_sans_limite(wf["steps"]) for sid in boucle} if appels else set()
    for i, branche, step in appels:
        label, lignes = f"étape « {wf['steps'][i].get('id') or f'n°{i + 1}'} »", pos[i]
        if branche:
            label, ligne = f"{label} : branche {branche}", pos[i]["_branches"].get(branche)
            lignes = {"path": ligne, "inputs": ligne}
        chemin = chemin_enfant(step["path"], dossier)
        raison = _probleme(chemin, pile, connus) or (refus_branche(step, dossier) if branche else None)
        if raison:
            issues.append(("error", lignes.get("path"), f"{label} : {raison}"))
            continue
        enfant = _lire_workflow(chemin)[1]
        entrees = enfant.get("inputs") or {}
        for nom in step.get("inputs") if isinstance(step.get("inputs"), dict) else ():
            if nom not in entrees:
                issues.append(("warn", lignes.get("inputs"),
                               f"{label} : l'entrée « {nom} » n'est pas déclarée dans {chemin.name}, elle sera ignorée"
                               f"{_suggest(nom, entrees)}"))
        if not branche and step.get("id") in sans_limite and "max_visits" not in step and \
                any(s.get("type") in TYPES_CSAGENT for s in etapes_incluses(enfant, chemin.parent)):
            issues.append(("warn", pos[i].get("_start"),
                           f"{label} : {chemin.name} appelle CSAgent et cette étape est dans un cycle sans limite ; "
                           f"ajoutez « max_visits »"))
    return issues


def check_file(path) -> list:
    """check() sur un fichier, sous-workflows compris."""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    return sorted(check(text) + check_sous_workflows(text, path.parent, path), key=lambda x: (x[1] is None, x[1] or 0))


def format_issues(name: str, issues: list) -> str:
    lines = []
    for level, line, msg in issues:
        mark = "✗" if level == "error" else "⚠"
        where = f"{name}:{line}" if line else name
        lines.append(f"  {mark} {where}  {msg}")
    return "\n".join(lines)


# ── aide ──────────────────────────────────────────────────────────────────────
def describe(markdown: bool = False) -> str:
    out = []
    types = node_types()

    def h(title, level=2):
        out.append(f"\n{'#' * level} {title}\n" if markdown else f"\n{title}\n{'─' * len(title)}")

    def row(name, desc, required=False):
        if markdown:
            out.append(f"- `{name}`{' *(obligatoire)*' if required else ''} : {desc}")
        else:
            out.append(f"  {name:<18}{desc}{' (obligatoire)' if required else ''}")

    out.append("# Référence du YAML CSFlow" if markdown else "RÉFÉRENCE DU YAML CSFLOW")
    out.append("_Générée par `python engine.py --nodes --md` à partir des `@register` de `nodes/`._"
               if markdown else "(générée à partir des @register de nodes/)")

    h("Fichier")
    for k, d in TOP_KEYS.items():
        row(k, d, k == "steps")

    h("Mots-clés de toute étape")
    for k, (d, req) in COMMON_KEYS.items():
        row(k, d, req)

    h("Types d'étape (valeurs de `type:`)")
    for name, (params, summary) in types.items():
        out.append(f"\n### {name}\n{summary}\n" if markdown else f"\n[{name}]  {summary}")
        if not params:
            out.append("- (aucun paramètre)" if markdown else "  (aucun paramètre)")
        for k, (d, req) in params.items():
            row(k, d, req)

    h("Variables {{…}}")
    for k, d in BUILTIN_VARS.items():
        out.append(f"- `{k}` : {d}" if markdown else f"  {k:<18}{d}")

    return "\n".join(out) + "\n"


# ── schéma JSON (autocomplétion VS Code, extension « YAML » de Red Hat) ───────
def json_schema() -> dict:
    def prop(key, desc):
        p = {"description": desc}
        if key in _JSON_TYPES:
            p["type"] = _JSON_TYPES[key]
        return p

    common = {k: prop(k, d) for k, (d, _) in COMMON_KEYS.items()}
    variants, branches = [], []                    # branches : les étapes permises dans une étape parallel
    for name, (params, summary) in node_types().items():
        props = dict(common)
        props["type"] = {"const": name, "description": summary}
        props.update({k: prop(k, d) for k, (d, _) in params.items()})
        variants.append({
            "title": name,
            "type": "object",
            "properties": props,
            "required": ["id", "type"] + [k for k, (_, req) in params.items() if req],
            "additionalProperties": False,
        })
        if name not in TYPES_INTERDITS:
            branches.append({**variants[-1], "properties": {k: p for k, p in props.items()
                                                            if (k in params and k not in _CLES_CSAGENT)
                                                            or k in ("type", "description")},
                             "required": [k for k in variants[-1]["required"] if k != "id"]})
    for variant in variants:
        if variant["title"] == "parallel":
            variant["properties"]["branches"].update(minProperties=1, additionalProperties={"oneOf": branches})
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "Workflow CSFlow",
        "type": "object",
        "properties": {
            "name":        {"type": "string", "description": TOP_KEYS["name"]},
            "description": {"type": "string", "description": TOP_KEYS["description"]},
            "category":    {"type": "string", "description": TOP_KEYS["category"]},
            "inputs":      {"type": "object", "description": TOP_KEYS["inputs"]},
            "state":       {
                "type": "object", "description": TOP_KEYS["state"],
                "additionalProperties": {
                    "type": "object",
                    "properties": {
                        "type":        {"enum": list(etat.TYPES), "description": "type de la variable"},
                        "reduce":      {"enum": list(etat.REGLES),
                                        "description": "règle de fusion appliquée par « set » (défaut : replace)"},
                        "default":     {"description": "valeur de départ (défaut : la valeur vide du type)"},
                        "description": {"type": "string", "description": "à quoi sert la variable"},
                    },
                    "required": ["type"],
                    "additionalProperties": False,
                },
            },
            "steps":       {"type": "array", "minItems": 1, "description": TOP_KEYS["steps"],
                            "items": {"oneOf": variants}},
        },
        "required": ["steps"],
        "additionalProperties": False,
    }