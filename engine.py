#!/usr/bin/env python3
"""
engine.py — Poor Man's n8n
──────────────────────────
Runs a YAML workflow file as a directed graph.

Steps are connected via `next`, `on_approve` and `on_reject` keys.
If no `next` is specified the engine falls back to array order
(backward-compatible with linear workflows).

Usage:
    python engine.py workflows/demo_autofix.yaml
    python engine.py workflows/demo_code_review.yaml
"""

import glob
import json
import os
import re
import sys
import time
import uuid
import datetime
from pathlib import Path

try:
    import yaml
except ImportError:
    print("Missing dependency — run: pip install pyyaml")
    sys.exit(1)

from nodes import REGISTRY
from nodes.route_node import branche_par_defaut
import console
from console import ecrire as print      # des branches parallel écrivent dans le même terminal
import schema
import etat
import jsonlogic
import sandbox
import safe_expr
import sauvegarde

# ── Windows : sortie UTF-8 + séquences ANSI (couleurs) dans la console ────────
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if os.name == "nt":
    os.system("")          # active le mode VT (couleurs ANSI) de la console Windows

# ── ANSI colours ──────────────────────────────────────────────────────────────
RST  = "\033[0m";  BOLD = "\033[1m";  DIM  = "\033[2m"
RED  = "\033[91m"; GRN  = "\033[92m"; YLW  = "\033[93m"; CYN = "\033[96m"

def c(col, text): return f"{col}{text}{RST}"
def rule():        print(c(DIM, "─" * 64))


# ── template resolution ───────────────────────────────────────────────────────
_VAR_RE = re.compile(r"\{\{(.+?)\}\}")


def _builtin(name: str):
    if name == "today": return datetime.date.today().isoformat()
    if name == "now":   return datetime.datetime.now().isoformat(timespec="seconds")
    if name.startswith("env."):
        return os.environ.get(name[4:], "")
    return None


def resolve(template, ctx: dict) -> str:
    if not isinstance(template, str):
        return template

    def _sub(m):
        return _as_text(_raw_value(m.group(1).strip(), ctx))

    return _VAR_RE.sub(_sub, template)


def _as_text(value) -> str:
    """Texte inséré dans un gabarit : un dict ou une liste devient du JSON compact
    (lisible par un LLM ou un autre programme), le reste passe par str() comme avant."""
    if isinstance(value, (dict, list, tuple)):
        try:
            return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)
        except (TypeError, ValueError):
            return str(value)
    return str(value)


def _raw_value(expr: str, ctx: dict):
    """Valeur brute (objet Python) d'un {{nom}} : variable intégrée, ou champ d'une étape (« output » par défaut).

    Le chemin après l'id d'étape peut descendre dans les dictionnaires et les listes, comme
    jsonlogic._var() : {{analyse.data.categorie}}, {{analyse.data.tags.0}}. Un chemin absent
    donne la chaîne vide."""
    bi = _builtin(expr)
    if bi is not None:
        return bi
    parts = expr.split(".", 1)
    sid   = parts[0]
    field = parts[1] if len(parts) > 1 else "output"
    result = ctx.get(sid, {})
    if not isinstance(result, dict):
        return ""
    if field in result:                  # champ direct, y compris un nom qui contiendrait un point
        return result[field]
    value = jsonlogic._var(result, field, _ABSENT)
    return "" if value is _ABSENT else value


_ABSENT = object()


def resolve_expr(expression, ctx: dict):
    """Comme `resolve`, mais pour une expression Python évaluée (transform, skip_if) : les valeurs insérées
    restent des données et ne deviennent jamais du code (voir safe_expr.py, issue #9)."""
    if not isinstance(expression, str):
        return expression
    return safe_expr.substitute(expression, lambda name: _raw_value(name, ctx))


def resolve_all(obj, ctx: dict):
    if isinstance(obj, str):  return resolve(obj, ctx)
    if isinstance(obj, dict): return {k: resolve_all(v, ctx) for k, v in obj.items()}
    if isinstance(obj, list): return [resolve_all(item, ctx) for item in obj]
    return obj


def resolve_value(obj, ctx: dict):
    """Comme `resolve_all`, mais un texte fait d'un seul {{gabarit}} garde le type de sa valeur : la liste
    {{analyse.data.tags}} reste une liste, un code retour reste un nombre (valeurs de `set:`)."""
    if isinstance(obj, str):
        seul = _VAR_RE.fullmatch(obj)
        return _raw_value(seul.group(1).strip(), ctx) if seul and "}}" not in seul.group(1) else resolve(obj, ctx)
    if isinstance(obj, dict): return {k: resolve_value(v, ctx) for k, v in obj.items()}
    if isinstance(obj, list): return [resolve_value(item, ctx) for item in obj]
    return obj


def eval_logic(rule, ctx: dict, on_error=None) -> bool:
    """Règle JsonLogic évaluée sur le contexte ({"var": "etape.output"}). Erreur = faux
    (signalée à on_error(exc) si fourni)."""
    try:
        return bool(jsonlogic.apply(rule, ctx))
    except Exception as exc:
        if on_error:
            on_error(exc)
        return False


def eval_expr(expr: str, ctx: dict) -> bool:
    resolved = resolve_expr(expr, ctx)
    try:
        safe_expr.check_expression(resolved)
        safe = {"__builtins__": {}, "true": True, "false": False}
        return bool(eval(resolved.strip(), safe, {}))
    except Exception:
        return False


# ── engine ────────────────────────────────────────────────────────────────────
# Keys stripped from step dict before passing params to a node handler.
_RESERVED = {
    "id", "type", "skip_if", "skip_if_logic", "next_if", "continue_on_error", "description",
    "next", "on_approve", "on_reject", "max_visits", "on_max_visits", "set",
}


MAX_STEP_RUNS = 500     # garde-fou contre les boucles créées par next_if / next


class WorkflowEngine:

    def __init__(self, workflow_path: str,
                 event_callback=None,
                 approval_wait=None,
                 input_wait=None,
                 inputs: dict | None = None,
                 cancel=None,
                 sandbox_roots=None,
                 sandbox_for=None,
                 checkpoint_dir=None,
                 resume_from=None,
                 resume_force=False,
                 _parent=None):
        """
        event_callback : callable(event: dict) — UI event bus (optional)
        approval_wait  : callable() -> str — blocks until human approves/rejects;
                         returns "approved" or "rejected" (optional; falls back
                         to terminal prompt)
        input_wait     : callable(request: dict) -> dict — blocks until the human submits
                         the text of a user_input step ({"text": ...} or {"cancelled": True})
        inputs         : dict — valeurs qui remplacent celles du bloc `inputs:` du workflow
                         (seules les clés déclarées dans le workflow sont prises en compte)
        sandbox_roots  : liste de dossiers (voir sandbox.py) : si elle est donnée, les étapes file_read / file_write
                         ne peuvent lire ou écrire que dedans
        cancel         : threading.Event — s'il est levé, le workflow s'arrête (avant l'étape suivante, ou tout
                         de suite pour une étape shell / python / agent en cours)
        sandbox_for    : callable(chemin: Path) -> liste | None — dossiers autorisés d'un sous-workflow, quand celui qui
                         l'appelle n'est pas restreint : un brouillon reste sous bac à sable même appelé par un autre
        checkpoint_dir : dossier des sauvegardes : l'état du lancement y est tenu à jour dans <run_id>/state.json
                         (voir sauvegarde.py) ; None = rien n'est écrit
        resume_from    : run_id d'un lancement sauvegardé dans checkpoint_dir : il repart de l'étape suivante, avec
                         le même run_id. Ses entrées sont celles de la sauvegarde (`inputs` est ignoré)
        resume_force   : True = reprend même si une étape à effet de bord (shell, file_write…) a été interrompue :
                         elle est rejouée
        _parent        : WorkflowEngine — moteur appelant, pour un sous-workflow (voir sous_moteur)
        """
        path = Path(workflow_path)
        if not path.exists():
            print(c(RED, f"\n  Workflow not found: {workflow_path}\n"))
            sys.exit(1)
        self.path = path
        self._parent = _parent
        self._prefixe = ""              # « appel/ » pour les étapes du sous-workflow appelé par l'étape « appel »
        self._text = path.read_text(encoding="utf-8")
        self.wf = yaml.safe_load(self._text)

        self.ctx: dict = {}
        self.visits: dict = {}          # {id d'étape: nombre de passages}, lisible par {{id.visits}}
        self._cb            = event_callback
        self._approval_wait = approval_wait
        self._input_wait    = input_wait
        self._cancel        = cancel
        self._sandbox_roots = sandbox_roots
        self._sandbox_for   = sandbox_for
        self._checkpoint_dir = checkpoint_dir
        self._resume_from = resume_from
        self._resume_force = resume_force
        self._debut = time.time()
        self._verrou = None
        self._masques: set = set()      # résultats relus d'une sauvegarde avec *** à la place d'un secret

        # Built-in run identifier — stable for the whole execution, path-safe
        _wf_name = re.sub(r"[^\w\-]", "_", (self.wf.get("name") or "run")).strip("_") or "run"
        # suffixe aléatoire : deux lancements dans la même seconde ne partagent ni sauvegarde, ni output/{{run_id}}/
        _run_id = f"{_wf_name}_{datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}_{uuid.uuid4().hex[:6]}"
        self.ctx["run_id"] = {"output": resume_from or _run_id}

        # Pre-seed ctx with workflow inputs
        for k, v in (self.wf.get("inputs") or {}).items():
            if inputs and k in inputs and not resume_from:
                v = inputs[k]
            self.ctx[k] = {"output": str(v), "value": v}

        # Variables d'état (bloc `state:`), lisibles par {{state.nom}} et {"var": "state.nom"}
        if self.wf.get("state"):
            self.ctx["state"] = etat.valeurs_initiales(self.wf["state"])

    @property
    def pile(self) -> tuple:
        """Fichiers ouverts, du workflow principal à celui-ci (appels circulaires et profondeur)."""
        return (*(self._parent.pile if self._parent else ()), self.path.resolve())

    def sous_moteur(self, chemin, inputs: dict, step_id: str, cancel=None, emettre=None) -> "WorkflowEngine":
        """Moteur d'un sous-workflow appelé par l'étape `step_id` : il partage les rappels de ce moteur.

        cancel  : demande d'arrêt à suivre (défaut : celle de ce moteur)
        emettre : reçoit ses événements à la place de l'interface ; une branche parallel les confie au fil du moteur"""
        chemin = Path(chemin)
        roots = self._sandbox_roots or (self._sandbox_for(chemin) if self._sandbox_for else None)
        enfant = WorkflowEngine(str(chemin), event_callback=self._relais(step_id, chemin.name, emettre or self._emit),
                                approval_wait=self._approval_wait, input_wait=self._input_wait, inputs=inputs,
                                cancel=cancel or self._cancel, sandbox_roots=roots, sandbox_for=self._sandbox_for,
                                _parent=self)
        enfant._prefixe = f"{self._prefixe}{step_id}/"
        return enfant

    def _relais(self, step_id: str, fichier: str, emettre):
        """Rappel d'événements d'un sous-workflow : les transmet au parent en les situant sous l'étape `step_id`.

        - step_id devient « appel/salut » et `parent` donne l'étape qui a appelé (« appel ») ;
        - workflow_start, _done, _error et _cancelled deviennent subworkflow_* avec step_id = « appel » : pour
          l'interface et l'historique, seul le workflow principal démarre et se termine."""
        if not self._cb:
            return None                           # terminal : les étapes de l'enfant écrivent dans la console

        def relayer(ev: dict):
            kind = ev.get("type")
            if kind == "workflow_warning":
                ev = {**ev, "message": f"étape « {step_id} » ({fichier}) : {ev.get('message', '')}"}
            elif kind in ("workflow_start", "workflow_done", "workflow_error", "workflow_cancelled"):
                ev = {**ev, "type": "sub" + kind, "step_id": step_id}
            else:
                parent = f"{step_id}/{ev['parent']}" if ev.get("parent") else step_id
                ev = {**ev, "step_id": f"{step_id}/{ev.get('step_id')}", "parent": parent}
            emettre(ev)
        return relayer

    def refus_branche(self, branche: dict) -> str | None:
        """Raison de ne pas exécuter une branche parallel, sinon None. --check le dit avant ; ici, le sous-workflow a pu
        changer depuis, ou le lancement vient du terminal."""
        return schema.refus_branche(branche, self.path.parent)

    # ── event helper ──────────────────────────────────────────────────────────
    def emettre(self, event: dict):
        """Transmet un événement déjà situé, venu d'une branche parallel : son sous-workflow, ou les réflexions de son agent."""
        self._emit(event)

    def _emit(self, event: dict):
        if self._cb:
            self._cb(event)

    def _store(self, sid: str, result: dict):
        """Range le résultat d'une étape dans ctx, avec son nombre de passages (`visits`)."""
        result["visits"] = self.visits[sid]
        self.ctx[sid] = result
        self._masques.discard(sid)

    @property
    def run_id(self) -> str:
        return self.ctx["run_id"]["output"]

    def _sauver(self, current_id: str | None, step_num: int, visits: dict, en_cours: str | None = None) -> None:
        """Écrit le point de reprise (voir sauvegarde.py). Une écriture impossible n'arrête pas le workflow : le
        lancement n'est plus sauvegardé, et l'état déjà écrit, devenu faux, est effacé."""
        if self._checkpoint_dir is None:
            return
        contenu = sauvegarde.masquer_ctx(self.ctx, self.wf.get("inputs") or {})
        contenu["masques"] = sorted({*contenu["masques"], *self._masques})
        try:
            sauvegarde.ecrire(self._checkpoint_dir, self.run_id, {
                "current_id": current_id, "en_cours": en_cours, "step_num": step_num, "visits": visits,
                "yaml_sha256": sauvegarde.empreinte(self._text), "fichier": self.path.name, "debut": self._debut,
                **contenu})
        except OSError as exc:
            sauvegarde.supprimer(self._checkpoint_dir, self.run_id)
            self._checkpoint_dir = None
            self._avertir(f"sauvegarde impossible ({exc}) : ce lancement ne pourra pas être repris")

    def _verrouiller(self) -> None:
        """Réserve la sauvegarde de ce lancement jusqu'à la fin de run(). Lève sauvegarde.DejaEnCours."""
        if self._checkpoint_dir is None:
            return
        try:
            self._verrou = sauvegarde.Verrou(self._checkpoint_dir, self.run_id)
        except OSError as exc:
            self._checkpoint_dir = None
            self._avertir(f"sauvegarde impossible ({exc}) : ce lancement ne pourra pas être repris")

    def _reprendre(self) -> dict:
        """Recharge l'état du lancement `resume_from`. Lève sauvegarde.RepriseRefusee."""
        dossier, run_id = self._checkpoint_dir, self._resume_from
        try:
            if dossier is None or sauvegarde.lire(dossier, run_id) is None:
                raise sauvegarde.RepriseRefusee("aucune sauvegarde pour ce lancement : relancez le workflow")
            self._verrouiller()
        except sauvegarde.DejaEnCours:
            raise sauvegarde.RepriseRefusee("ce lancement est encore en cours d'exécution") from None
        repris = sauvegarde.charger(dossier, run_id, self._text, self.path.parent, self._resume_force)
        entrees = {k: self.ctx[k] for k in self.wf.get("inputs") or {}}      # une entrée secrète est relue dans le YAML
        self.ctx = {**entrees, **repris["ctx"], "run_id": {"output": run_id}}
        self.visits = dict(repris["visits"])
        self._masques = set(repris.get("masques") or ())
        self._debut = repris.get("debut", self._debut)
        return repris

    def _avertir(self, message: str) -> None:
        print(c(YLW, f"  ⚠  {message}"))
        self._emit({"type": "workflow_warning", "message": message})

    def _apply_set(self, step: dict) -> str | None:
        """Applique le bloc `set:` d'une étape terminée. Renvoie la raison de l'échec, sinon None.

        Toutes les valeurs sont calculées sur l'état d'avant l'étape, puis rangées ensemble : l'ordre des lignes de
        `set:` ne compte pas, et un échec ne laisse aucune variable modifiée."""
        if not step.get("set"):
            return None
        nouveau = dict(self.ctx["state"])
        for nom, valeur in step["set"].items():
            try:
                nouveau[nom] = etat.fusionner(nouveau[nom], self._valeur_set(nom, valeur), self.wf["state"][nom])
            except ValueError as exc:
                return f"set, variable « {nom} » : {exc}"
        self.ctx["state"] = nouveau
        for nom in step["set"]:
            print(c(DIM, f"  state.{nom} = {etat.apercu(nouveau[nom])}"))
        return None

    def _valeur_set(self, nom: str, valeur):
        """Valeur d'une ligne de `set:` : règle JsonLogic évaluée sur ctx, sinon gabarits résolus."""
        if not jsonlogic.est_regle(valeur):
            return resolve_value(valeur, self.ctx)
        try:
            resultat = jsonlogic.apply(valeur, self.ctx)
        except Exception as exc:
            raise ValueError(f"règle JsonLogic {etat.apercu(valeur)} impossible à évaluer ({exc})") from None
        # « and », « or » et « var » rendent une valeur quelconque : une variable booléenne en garde le vrai ou le faux.
        # Un texte est converti plus tard : la sortie "False" d'une étape doit donner faux, pas « texte non vide ».
        if self.wf["state"][nom]["type"] == "boolean" and not isinstance(resultat, str):
            return bool(resultat)
        return resultat

    def _set_echoue(self, step: dict, sid: str, probleme: str, duree: float = 0) -> bool:
        """Signale un `set:` impossible. True si le workflow continue (continue_on_error, variables inchangées)."""
        if step.get("continue_on_error"):
            print(c(YLW, f"  ⚠  {probleme} (variables inchangées)"))
            self._emit({"type": "workflow_warning", "message": f"étape « {sid} » : {probleme} (variables inchangées)"})
            return True
        print(c(RED, f"  ✗  {probleme}"))
        self.ctx[sid]["status"] = "error"
        self._emit({"type": "step_error", "step_id": sid, "output": probleme, "duration": duree, "returncode": None})
        self._abort()
        return False

    # ── exécution d'une étape (partagée avec les branches de l'étape parallel) ─
    def parametres(self, step: dict, sid: str) -> dict:
        """Paramètres passés au nœud d'une étape : gabarits résolus sur ctx, et rappels internes (clés en _)."""
        stype  = step.get("type")
        bruts  = {k: v for k, v in step.items() if k not in _RESERVED}
        # Les branches gardent leurs gabarits : chacune passera ici à son tour. Résolues deux fois, elles liraient un
        # {{…}} venu de la sortie d'une étape, et l'expression d'un transform deviendrait du code (issue #9).
        branches = {"branches": bruts.pop("branches", None)} if stype == "parallel" else {}
        params = {**resolve_all(bruts, self.ctx), **branches}
        if stype == "transform":
            # expression Python : les valeurs restent des données (jamais du code), issue #9
            params["expression"] = resolve_expr(step.get("expression", ""), self.ctx)
        # Inject runtime callbacks into params (not visible in YAML)
        if self._cb:
            params["_callback"] = lambda ev: self._cb({**ev, "step_id": sid})
        if self._approval_wait:
            params["_wait_approval"] = self._approval_wait
        if self._input_wait:
            params["_wait_input"] = self._input_wait
        if self._cancel is not None:
            params["_cancel"] = self._cancel
        params["_step_id"] = f"{self._prefixe}{sid}"
        if stype in ("workflow", "parallel"):
            params["_engine"], params["_step_id"] = self, sid
        return params

    def executer(self, step: dict, params: dict) -> dict:
        """Exécute le nœud d'une étape, ou la refuse si elle sort du bac à sable."""
        blocked = (sandbox.violation(params.get("path", ""), self._sandbox_roots)
                   if self._sandbox_roots and step["type"] in sandbox.FILE_STEP_TYPES else None)
        return {"output": blocked, "status": "error"} if blocked else REGISTRY[step["type"]](params)

    def annoncer_debut(self, sid: str, stype: str, **champs) -> None:
        self._emit({"type": "step_start", "step_id": sid, "step_type": stype, **champs})

    def annoncer_branches(self, sid: str, branches: list) -> None:
        """Une étape parallel démarre : l'interface et l'historique rangent ses branches sous elle, comme les étapes
        d'un sous-workflow."""
        self._emit({"type": "branches_start", "step_id": sid, "steps": [
            {"id": b["id"], "type": b["type"], "description": b.get("description", "")} for b in branches]})

    def annoncer(self, sid: str, result: dict, duree: float, **champs) -> str:
        """Affiche le résultat d'une étape et émet step_done ou step_error, avec `champs` en plus. Renvoie sa sortie."""
        erreur = result.get("status") == "error"
        raw    = str(result.get("output", "error" if erreur else ""))
        limite = 200 if erreur else 120
        prev   = raw[:limite].replace("\n", " ⏎ ") + ("…" if len(raw) > limite else "")
        if "parent" in champs:                    # branche : dire laquelle, elles finissent dans n'importe quel ordre
            prev = f"{sid} : {prev}"
        print(c(RED, f"  ✗  {prev}") if erreur else c(GRN, f"  ✓  {prev}"))
        self._emit({"type": "step_error" if erreur else "step_done", "step_id": sid, "output": raw,
                    "duration": duree, "returncode": result.get("returncode"), **champs})
        return raw

    # ── graph helpers ─────────────────────────────────────────────────────────
    def _build_index(self, steps: list) -> dict:
        """Build {step_id: step_dict} and inject implicit `_array_next` links."""
        index = {}
        for i, step in enumerate(steps):
            sid = step.get("id", f"step_{i+1}")
            s   = dict(step)
            s["_array_next"] = steps[i + 1].get("id") if i + 1 < len(steps) else None
            index[sid] = s
        return index

    def _next_id(self, step: dict, result: dict) -> str | None:
        """Determine which step to execute next based on the step definition."""
        stype = step.get("type", "")

        # Terminal node — always stop
        if stype == "end":
            return None

        # Branch node — follow the approval answer
        if stype == "human_approval":
            answer = result.get("answer", "rejected")
            return step.get("on_approve") if answer == "approved" \
                   else step.get("on_reject")

        # Étape route : le choix de CSAgent ; sans choix (étape sautée, erreur tolérée), la branche par défaut
        if stype == "route":
            return result.get("choix") or branche_par_defaut(step)

        # Conditional routing (JsonLogic) : première branche vraie ; sans « when » = branche par défaut.
        # Aucune branche ne convient -> on retombe sur next / l'ordre de la liste.
        for i, branch in enumerate(step.get("next_if") or []):
            if not isinstance(branch, dict):
                continue
            if "when" not in branch or eval_logic(
                    branch["when"], self.ctx,
                    on_error=lambda e, i=i: print(c(YLW, f"  ⚠  next_if[{i}] : {e}"))):
                return branch.get("goto")

        # Explicit next
        if "next" in step:
            return step["next"]

        # Backward-compat: implicit array order
        return step.get("_array_next")

    # ── main run loop ─────────────────────────────────────────────────────────
    def run(self) -> dict:
        """Exécute le workflow et renvoie son résultat :

            {"status": "done" | "error" | "cancelled",
             "message": message de l'étape end, de l'erreur ou de l'arrêt ("" sans étape end),
             "step_id": étape où le lancement s'est terminé (None avant la première étape),
             "ctx": self.ctx}

        Les événements (event_callback) sont émis exactement comme avant ; un appelant qui ignore
        la valeur renvoyée ne voit aucune différence."""
        try:
            return self._run()
        finally:
            if self._verrou:
                self._verrou.liberer()
            if self._parent is None:              # un sous-workflow laisse ouverts les serveurs MCP de son parent
                try:                              # ferme les serveurs MCP ouverts par ce workflow
                    import mcp_client
                    mcp_client.close_all()
                except Exception:
                    pass

    def _result(self, status: str, message: str = "", step_id: str | None = None) -> dict:
        return {"status": status, "message": message, "step_id": step_id, "ctx": self.ctx}

    def _run(self) -> dict:
        name  = self.wf.get("name", "workflow")
        desc  = self.wf.get("description", "")
        steps = self.wf.get("steps", [])

        index = self._build_index(steps)

        self._emit({"type": "workflow_start", "name": name,
                    "description": desc.strip(), "run_id": self.run_id,
                    **({"resumed": True} if self._resume_from else {}),
                    "total": len(steps), "steps": [
                        {"id": s.get("id", f"step_{i+1}"),
                         "type": s.get("type", "unknown"),
                         "description": s.get("description", ""),
                         "next": s.get("next"),
                         "next_if": s.get("next_if"),
                         "choices": s.get("choices"),
                         "default": s.get("default"),
                         "on_approve": s.get("on_approve"),
                         "on_reject": s.get("on_reject")}
                        for i, s in enumerate(steps)
                    ]})

        # ── reprise : avant tout contrôle, pour dire « modifié » plutôt que « invalide » si le fichier a changé ──
        repris = None
        if self._resume_from:
            try:
                repris = self._reprendre()
            except sauvegarde.RepriseRefusee as exc:
                print(c(RED, f"\n  ✗  Reprise impossible : {exc}\n"))
                self._emit({"type": "workflow_error", "message": f"Reprise impossible : {exc}"})
                return self._result("error", f"Reprise impossible : {exc}")

        # ── pré-contrôle du fichier : fautes de frappe, types inconnus, cibles manquantes ──
        issues = schema.check(self._text)
        if issues:
            print(c(YLW, f"\n  Contrôle de {self.path.name} :"))
            print(schema.format_issues(self.path.name, issues))
            for level, line, msg in issues:
                where = f"ligne {line} : " if line else ""
                self._emit({"type": "workflow_warning" if level == "warn" else "workflow_error",
                            "message": f"{where}{msg}"})
            if any(level == "error" for level, _, _ in issues):
                print(c(RED, "\n  ✗  Workflow non exécuté : corrige les erreurs ci-dessus "
                             "(python engine.py --check <fichier>).\n"))
                first = next((line, msg) for level, line, msg in issues if level == "error")
                where = f"ligne {first[0]} : " if first[0] else ""
                return self._result("error", f"Workflow non exécuté : {where}{first[1]}")

        if not console.en_branche():               # dans une branche, chaque ligne dit déjà laquelle
            print(c(BOLD, "\n╔══════════════════════════════════════════════════════════╗"))
            print(c(BOLD, f"║  🔧  {name:<54}║"))
            if desc:
                line = desc.strip().splitlines()[0][:54]
                print(c(BOLD, f"║  {c(DIM, line):<62}║"))
            print(c(BOLD, "╚══════════════════════════════════════════════════════════╝\n"))

        step_num = 0
        total    = len(steps)
        # Start from the first step
        current_id = steps[0].get("id", "step_1") if steps else None
        last_id    = None
        if repris:
            current_id, step_num = repris["current_id"], repris["step_num"]
            print(c(CYN, f"  ↻  Reprise du lancement {self.run_id} à l'étape « {current_id} »\n"))
            if self._masques:
                self._avertir(f"valeurs secrètes masquées dans la sauvegarde ({', '.join(sorted(self._masques))}) : une étape "
                              f"qui les relit reçoit ***. Un secret lu par {{{{env.NOM}}}} n'est pas concerné")
        else:
            self._verrouiller()

        while current_id:
            if self._stopped():
                return self._cancelled(current_id)
            step = index.get(current_id)
            if step is None:
                print(c(RED, f"  ✗  Unknown step id: '{current_id}'"))
                self._emit({"type": "workflow_error",
                            "message": f"Unknown step id: '{current_id}'"})
                return self._result("error", f"Unknown step id: '{current_id}'", current_id)

            avant = (step_num, dict(self.visits))         # compteurs du point de reprise : sans le passage qui commence
            step_num += 1
            if step_num > MAX_STEP_RUNS:
                msg = f"Plus de {MAX_STEP_RUNS} étapes exécutées : boucle probable (next_if / next)"
                print(c(RED, f"  ✗  {msg}"))
                self._emit({"type": "workflow_error", "message": msg})
                self._sauver(None, *avant)       # une reprise s'arrêterait au même endroit
                return self._result("error", msg, current_id)
            sid   = step.get("id",   current_id)
            stype = step.get("type", "unknown")
            last_id = sid

            rule()
            print(c(BOLD, f"  [{step_num}/{total}] {sid}") + c(DIM, f"  ({stype})"))

            # ── max_visits : le passage de trop n'exécute pas l'étape ───────
            limit = step.get("max_visits")
            if limit is not None and self.visits.get(sid, 0) >= limit:
                target = step.get("on_max_visits")
                if target:                       # sortie de secours : on saute l'étape et on va à la cible
                    print(c(YLW, f"  ⏭  max_visits ({limit}) atteint → {target}"))
                    self._emit({"type": "step_skip", "step_id": sid, "index": step_num, "total": total,
                                "cause": "max_visits", "reason": f"max_visits ({limit}) atteint"})
                    current_id = target
                    continue
                msg = f"étape « {sid} » : max_visits ({limit}) atteint"
                print(c(RED, f"  ✗  {msg}"))
                self._emit({"type": "workflow_error", "message": msg})
                self._sauver(None, *avant)       # une reprise s'arrêterait au même endroit
                return self._result("error", msg, sid)

            # Un passage compte même si l'étape est ensuite sautée par skip_if
            self.visits[sid] = self.visits.get(sid, 0) + 1

            # ── skip_if ────────────────────────────────────────────────────
            skip_expr = step.get("skip_if")
            skip_rule = step.get("skip_if_logic")
            if (skip_expr and eval_expr(str(skip_expr), self.ctx)) or \
               (skip_rule is not None and eval_logic(skip_rule, self.ctx)):
                print(c(YLW, "  ⏭  skipped"))
                self._store(sid, {"output": "", "status": "skipped"})
                # Une étape sautée poursuit le flux normal, comme si elle avait réussi : pour une porte
                # (human_approval) c'est on_approve. Personne n'a refusé : suivre on_reject provoquait des boucles.
                current_id = self._next_id(step, {"answer": "approved"})
                self._sauver(current_id, step_num, self.visits)
                self._emit({"type": "step_skip", "step_id": sid, "index": step_num,
                            "total": total, "reason": str(skip_expr if skip_expr else skip_rule)})
                continue

            # Point de reprise tant que l'étape n'a pas abouti : ni une erreur, ni un arrêt ne le change
            self._sauver(sid, *avant, en_cours=sid)
            self.annoncer_debut(sid, stype, index=step_num, total=total)

            # ── handle terminal `end` type inline ─────────────────────────
            if stype == "end":
                msg = resolve(step.get("message", ""), self.ctx)
                if msg:
                    print(c(GRN, f"  {msg}"))
                self._store(sid, {"output": msg, "status": "ok"})
                probleme = self._apply_set(step)
                if probleme and not self._set_echoue(step, sid, probleme):
                    return self._result("error", probleme, sid)
                self._sauver(None, step_num, self.visits)
                self._emit({"type": "step_done", "step_id": sid, "output": msg})
                rule()
                print(c(BOLD, c(GRN, "\n  ✅  Workflow complete.\n")))
                self._emit({"type": "workflow_done"})
                return self._result("done", msg, sid)

            # ── resolve params & dispatch ──────────────────────────────────
            params = self.parametres(step, sid)

            if stype not in REGISTRY:
                msg = f"Unknown node type: '{stype}'"
                print(c(RED, f"  ✗  {msg}"))
                self._store(sid, {"output": "", "status": "error"})
                self._emit({"type": "step_error", "step_id": sid, "output": msg})
                if not step.get("continue_on_error"):
                    self._abort()
                    return self._result("error", msg, sid)
                current_id = self._next_id(step, {})
                continue

            t0     = time.time()
            result = self.executer(step, params)
            dur    = round(time.time() - t0, 1)
            self._store(sid, result)

            if self._stopped():                  # arrêt demandé pendant l'étape
                # Une étape qui a quand même abouti (requête HTTP…) ne sera pas rejouée. Une validation, si : l'arrêt
                # la libère avec un refus que personne n'a donné.
                if result.get("status") != "error" and stype != "human_approval" and not self._apply_set(step):
                    self._sauver(self._next_id(step, result), step_num, self.visits)
                return self._cancelled(sid)

            # ── set : variables d'état, sauf si l'étape a échoué et arrête le workflow ──
            if result.get("status") != "error" or step.get("continue_on_error"):
                probleme = self._apply_set(step)
                if probleme and not self._set_echoue(step, sid, probleme, dur):
                    return self._result("error", probleme, sid)

            # Étape faite : le point de reprise avance avant que l'interface l'apprenne
            if result.get("status") != "error" or step.get("continue_on_error"):
                current_id = self._next_id(step, result)
                self._sauver(current_id, step_num, self.visits)

            # ── print & emit outcome ───────────────────────────────────────
            echec = result.get("status") == "error"
            raw = self.annoncer(sid, result, dur,
                                **({"raison": result["raison"]} if stype == "route" and not echec else {}))
            if echec and not step.get("continue_on_error"):
                self._abort()
                return self._result("error", raw, sid)

        rule()
        print(c(BOLD, c(GRN, "\n  ✅  Workflow complete.\n")))
        self._emit({"type": "workflow_done"})
        return self._result("done", "", last_id)

    def _stopped(self) -> bool:
        return self._cancel is not None and self._cancel.is_set()

    def _cancelled(self, step_id) -> dict:
        rule()
        print(c(YLW, "\n  ■  Workflow arrêté à la demande de l'utilisateur.\n"))
        self._emit({"type": "workflow_cancelled", "step_id": step_id, "message": "Arrêté par l'utilisateur"})
        return self._result("cancelled", "Arrêté par l'utilisateur", step_id)

    def _abort(self):
        rule()
        print(c(RED, "\n  ✗  Workflow aborted.\n"))
        self._emit({"type": "workflow_error", "message": "Workflow aborted"})


# ── entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    args = sys.argv[1:]

    if "--nodes" in args:                      # aide : types d'étape et paramètres
        print(schema.describe(markdown="--md" in args))
        sys.exit(0)

    if "--schema" in args:                     # schéma JSON pour l'éditeur (VS Code)
        import json
        print(json.dumps(schema.json_schema(), indent=2, ensure_ascii=False))
        sys.exit(0)

    if "--check" in args:                      # validation sans exécution
        files = []
        for a in args:
            if a.startswith("--"):
                continue
            # cmd.exe (Windows) ne développe pas « * » : on le fait ici ; bash l'a déjà fait sous Linux
            files += sorted(glob.glob(a)) or [a]
        if not files:
            print("\nUsage:  python engine.py --check workflows\\*.yaml\n")
            sys.exit(1)
        failed = False
        for f in files:
            issues = schema.check_file(f)
            name = Path(f).name
            if not issues:
                print(c(GRN, f"  ✓ {name}  aucun problème"))
                continue
            print(schema.format_issues(name, issues))
            failed = failed or any(level == "error" for level, _, _ in issues)
        sys.exit(1 if failed else 0)

    if not args:
        print("\nUsage:")
        print("  python engine.py <workflow.yaml>        exécuter un workflow")
        print("  python engine.py --check <f.yaml> ...   valider sans exécuter")
        print("  python engine.py --nodes [--md]         lister les types d'étape et leurs paramètres")
        print("  python engine.py --schema               schéma JSON (autocomplétion VS Code)\n")
        sys.exit(1)

    WorkflowEngine(args[0]).run()